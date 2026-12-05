use crate::error::Error;
use base64::{engine::general_purpose::STANDARD, Engine as _};
use image::{
    codecs::png::PngEncoder,
    imageops::{crop_imm, resize, FilterType},
    DynamicImage, ExtendedColorType, ImageDecoder, ImageEncoder, ImageFormat, ImageReader, Limits,
    RgbaImage,
};
use serde::{Deserialize, Serialize};
use std::{
    fs::{self, File},
    io::{Cursor, ErrorKind, Read, Write},
    path::{Path, PathBuf},
    sync::{Arc, Mutex},
    time::{Duration, Instant},
};
use tauri::{Manager, State, WebviewWindow};

const FILE_LIMIT: u64 = 20 * 1024 * 1024;
const IMAGE_EDGE: u32 = 8192;
const MAX_PIXELS: u64 = 24_000_000;
const MAX_ALLOC: u64 = 128 * 1024 * 1024;
const MASTER_EDGE: u32 = 1024;
const MASTER_BYTES: u64 = 5 * 1024 * 1024;
const PREVIEW_EDGE: u32 = 768;
const DISPLAY_EDGE: u32 = 256;
const DRAFT_TTL: Duration = Duration::from_secs(600);
const AVATAR_FILE: &str = "user-avatar.png";

#[derive(Default)]
pub struct AvatarStore {
    request: tokio::sync::Mutex<()>,
    draft: Arc<Mutex<Option<Draft>>>,
}

struct Draft {
    token: String,
    created: Instant,
    source: RgbaImage,
}

#[derive(Deserialize)]
#[serde(tag = "kind", rename_all = "snake_case", deny_unknown_fields)]
pub enum Request {
    Load,
    Pick,
    Save { token: String, crop: Crop },
    Discard { token: String },
    Reset,
}

#[derive(Clone, Copy, Deserialize)]
#[serde(deny_unknown_fields)]
pub struct Crop {
    x: u32,
    y: u32,
    edge: u32,
}

#[derive(Serialize)]
#[serde(tag = "kind", rename_all = "snake_case")]
pub enum Reply {
    Current {
        image: Option<String>,
    },
    Draft {
        token: String,
        width: u32,
        height: u32,
        preview: String,
    },
    Dismissed,
}

#[tauri::command]
pub async fn profile_avatar(
    window: WebviewWindow,
    store: State<'_, AvatarStore>,
    request: Request,
) -> Result<Reply, Error> {
    if window.label() != "main" {
        return Err(Error::Identity);
    }
    let _request = store.request.try_lock().map_err(|_| Error::Busy)?;
    let directory = window
        .path()
        .app_local_data_dir()
        .map_err(|_| Error::Io)?
        .join("personalization");
    let draft = Arc::clone(&store.draft);
    let selected = if matches!(request, Request::Pick) {
        let mut paths = pick_avatar(window).await?;
        paths.pop()
    } else {
        None
    };
    tauri::async_runtime::spawn_blocking(move || {
        let mut draft = draft.lock().map_err(|_| Error::Io)?;
        apply(&directory, &mut draft, request, selected)
    })
    .await
    .map_err(|_| Error::Io)?
}

#[cfg(windows)]
async fn pick_avatar(window: WebviewWindow) -> Result<Vec<PathBuf>, Error> {
    crate::file_picker::select_files(
        window,
        "选择用户头像",
        "图片文件\0*.png;*.jpg;*.jpeg;*.webp;*.bmp;*.gif\0",
        false,
    )
    .await
}

#[cfg(not(windows))]
async fn pick_avatar(_: WebviewWindow) -> Result<Vec<PathBuf>, Error> {
    Err(Error::MissingComponent)
}

fn apply(
    directory: &Path,
    draft: &mut Option<Draft>,
    request: Request,
    selected: Option<PathBuf>,
) -> Result<Reply, Error> {
    match request {
        Request::Load => Ok(Reply::Current {
            image: load(directory)?,
        }),
        Request::Pick => {
            *draft = None;
            if let Some(path) = selected {
                stage(draft, &path)
            } else {
                Ok(Reply::Dismissed)
            }
        }
        Request::Save { token, crop } => {
            let chosen = draft
                .as_ref()
                .filter(|value| matches_draft(value, &token))
                .ok_or(Error::BadInput)?;
            let image = crop_avatar(&chosen.source, crop)?;
            let display = image_url(&image, DISPLAY_EDGE)?;
            write_master(directory, &image)?;
            *draft = None;
            Ok(Reply::Current {
                image: Some(display),
            })
        }
        Request::Discard { token } => {
            if draft.as_ref().is_some_and(|value| value.token == token) {
                *draft = None;
            }
            Ok(Reply::Dismissed)
        }
        Request::Reset => {
            match fs::remove_file(directory.join(AVATAR_FILE)) {
                Ok(()) => {}
                Err(error) if error.kind() == ErrorKind::NotFound => {}
                Err(_) => return Err(Error::Io),
            }
            *draft = None;
            Ok(Reply::Current { image: None })
        }
    }
}

fn stage(draft: &mut Option<Draft>, path: &Path) -> Result<Reply, Error> {
    #[cfg(windows)]
    if !crate::file_picker::is_local_path(path) {
        return Err(Error::BadInput);
    }
    let actual = fs::canonicalize(path).map_err(|_| Error::Io)?;
    #[cfg(windows)]
    if !crate::file_picker::is_local_path(&actual) {
        return Err(Error::BadInput);
    }
    let data = read_file(&actual, FILE_LIMIT)?;
    let source = decode(&data, None, IMAGE_EDGE, MAX_PIXELS)?;
    let preview = image_url(&source, PREVIEW_EDGE)?;
    let token = new_token()?;
    let (width, height) = source.dimensions();
    *draft = Some(Draft {
        token: token.clone(),
        created: Instant::now(),
        source,
    });
    Ok(Reply::Draft {
        token,
        width,
        height,
        preview,
    })
}

#[cfg(windows)]
fn new_token() -> Result<String, Error> {
    let mut entropy = [0u8; 24];
    getrandom::fill(&mut entropy).map_err(|_| Error::Io)?;
    Ok(base64::engine::general_purpose::URL_SAFE_NO_PAD.encode(entropy))
}

#[cfg(not(windows))]
fn new_token() -> Result<String, Error> {
    // Native selection is Windows-only.
    Err(Error::MissingComponent)
}

fn matches_draft(draft: &Draft, token: &str) -> bool {
    token.len() == 32 && draft.token == token && draft.created.elapsed() < DRAFT_TTL
}

fn read_file(path: &Path, limit: u64) -> Result<Vec<u8>, Error> {
    let metadata = fs::symlink_metadata(path).map_err(|_| Error::Io)?;
    if !metadata.is_file() || !(1..=limit).contains(&metadata.len()) {
        return Err(Error::BadInput);
    }
    let file = File::open(path).map_err(|_| Error::Io)?;
    let mut bytes = Vec::new();
    file.take(limit + 1)
        .read_to_end(&mut bytes)
        .map_err(|_| Error::Io)?;
    if bytes.is_empty() || bytes.len() as u64 > limit {
        return Err(Error::BadInput);
    }
    Ok(bytes)
}

fn decode(
    bytes: &[u8],
    required: Option<ImageFormat>,
    edge: u32,
    pixels: u64,
) -> Result<RgbaImage, Error> {
    let mut reader = ImageReader::new(Cursor::new(bytes))
        .with_guessed_format()
        .map_err(|_| Error::BadInput)?;
    let format = reader.format().ok_or(Error::BadInput)?;
    if !matches!(
        format,
        ImageFormat::Png
            | ImageFormat::Jpeg
            | ImageFormat::WebP
            | ImageFormat::Gif
            | ImageFormat::Bmp
    ) || required.is_some_and(|required| required != format)
    {
        return Err(Error::BadInput);
    }
    let mut limits = Limits::default();
    limits.max_image_width = Some(edge);
    limits.max_image_height = Some(edge);
    limits.max_alloc = Some(MAX_ALLOC);
    reader.limits(limits.clone());
    let mut decoder = reader.into_decoder().map_err(|_| Error::BadInput)?;
    let (width, height) = decoder.dimensions();
    if width == 0
        || height == 0
        || u64::from(width) * u64::from(height) > pixels
        || decoder.total_bytes() > MAX_ALLOC
    {
        return Err(Error::BadInput);
    }
    limits
        .reserve(decoder.total_bytes())
        .map_err(|_| Error::BadInput)?;
    decoder.set_limits(limits).map_err(|_| Error::BadInput)?;
    let orientation = decoder.orientation().map_err(|_| Error::BadInput)?;
    let mut image = DynamicImage::from_decoder(decoder).map_err(|_| Error::BadInput)?;
    image.apply_orientation(orientation);
    Ok(image.into_rgba8())
}

fn crop_avatar(source: &RgbaImage, crop: Crop) -> Result<RgbaImage, Error> {
    if crop.edge == 0
        || crop.x.saturating_add(crop.edge) > source.width()
        || crop.y.saturating_add(crop.edge) > source.height()
    {
        return Err(Error::BadInput);
    }
    let square = crop_imm(source, crop.x, crop.y, crop.edge, crop.edge);
    let mut image = resize(&*square, MASTER_EDGE, MASTER_EDGE, FilterType::Lanczos3);
    let radius = f64::from(MASTER_EDGE) / 2.0;
    for (x, y, pixel) in image.enumerate_pixels_mut() {
        let dx = f64::from(x) + 0.5 - radius;
        let dy = f64::from(y) + 0.5 - radius;
        let coverage = (radius + 0.5 - dx.hypot(dy)).clamp(0.0, 1.0);
        let alpha = (f64::from(pixel[3]) * coverage).round() as u8;
        if alpha == 0 {
            pixel.0 = [0; 4];
        } else {
            pixel[3] = alpha;
        }
    }
    Ok(image)
}

fn png(image: &RgbaImage, writer: impl Write) -> Result<(), Error> {
    PngEncoder::new(writer)
        .write_image(
            image.as_raw(),
            image.width(),
            image.height(),
            ExtendedColorType::Rgba8,
        )
        .map_err(|_| Error::Io)
}

fn image_url(image: &RgbaImage, longest: u32) -> Result<String, Error> {
    let (width, height) = image.dimensions();
    let edge = width.max(height);
    let mut bytes = Vec::new();
    if edge > longest {
        let scaled = resize(
            image,
            (width * longest / edge).max(1),
            (height * longest / edge).max(1),
            FilterType::Lanczos3,
        );
        png(&scaled, &mut bytes)?;
    } else {
        png(image, &mut bytes)?;
    }
    Ok(format!("data:image/png;base64,{}", STANDARD.encode(bytes)))
}

fn write_master(directory: &Path, image: &RgbaImage) -> Result<(), Error> {
    fs::create_dir_all(directory).map_err(|_| Error::Io)?;
    let mut temporary = tempfile::NamedTempFile::new_in(directory).map_err(|_| Error::Io)?;
    png(image, &mut temporary)?;
    temporary.as_file().sync_all().map_err(|_| Error::Io)?;
    temporary
        .persist(directory.join(AVATAR_FILE))
        .map_err(|_| Error::Io)?;
    Ok(())
}

fn load(directory: &Path) -> Result<Option<String>, Error> {
    let path = directory.join(AVATAR_FILE);
    match fs::symlink_metadata(&path) {
        Ok(_) => {}
        Err(error) if error.kind() == ErrorKind::NotFound => return Ok(None),
        Err(_) => return Err(Error::Io),
    }
    let bytes = read_file(&path, MASTER_BYTES)?;
    let image = decode(
        &bytes,
        Some(ImageFormat::Png),
        MASTER_EDGE,
        u64::from(MASTER_EDGE).pow(2),
    )?;
    if image.dimensions() != (MASTER_EDGE, MASTER_EDGE) {
        return Err(Error::BadInput);
    }
    Ok(Some(image_url(&image, DISPLAY_EDGE)?))
}

#[cfg(test)]
mod tests {
    use super::*;
    use image::Rgba;

    #[test]
    fn bounds_and_round_crop_use_owned_source_pixels() {
        let source = RgbaImage::from_fn(8, 4, |x, _| {
            if x >= 4 {
                Rgba([220, 30, 30, 255])
            } else {
                Rgba([10, 60, 80, 255])
            }
        });
        let crop = Crop {
            x: 4,
            y: 0,
            edge: 4,
        };
        let image = crop_avatar(&source, crop).unwrap();
        assert_eq!(image.dimensions(), (1024, 1024));
        assert_eq!(image.get_pixel(0, 0).0, [0, 0, 0, 0]);
        assert_eq!(image.get_pixel(512, 512).0, [220, 30, 30, 255]);
        assert!(crop_avatar(
            &source,
            Crop {
                x: u32::MAX,
                ..crop
            }
        )
        .is_err());
        assert!(crop_avatar(&source, Crop { edge: 0, ..crop }).is_err());
    }

    #[test]
    fn atomic_replacement_reload_and_reset_use_fixed_asset() {
        let directory = tempfile::tempdir().unwrap();
        let directory = directory.path();
        assert!(load(directory).unwrap().is_none());
        let source = RgbaImage::from_pixel(8, 4, Rgba([0, 255, 0, 255]));
        let mut draft = Some(Draft {
            token: "a".repeat(32),
            created: Instant::now(),
            source,
        });
        let crop = Crop {
            x: 2,
            y: 0,
            edge: 4,
        };
        let saved = apply(
            directory,
            &mut draft,
            Request::Save {
                token: "a".repeat(32),
                crop,
            },
            None,
        )
        .unwrap();
        let Reply::Current {
            image: Some(display),
        } = saved
        else {
            panic!("expected saved avatar")
        };
        assert!(display.starts_with("data:image/png;base64,"));
        assert!(draft.is_none());
        assert_eq!(load(directory).unwrap(), Some(display));
        let path = directory.join(AVATAR_FILE);
        let original = fs::read(&path).unwrap();
        assert!(apply(
            directory,
            &mut draft,
            Request::Save {
                token: "a".repeat(32),
                crop
            },
            None
        )
        .is_err());
        assert_eq!(fs::read(&path).unwrap(), original);
        let new_image = RgbaImage::from_pixel(MASTER_EDGE, MASTER_EDGE, Rgba([255, 0, 0, 255]));
        write_master(directory, &new_image).unwrap();
        assert_ne!(fs::read(&path).unwrap(), original);
        assert_eq!(directory.read_dir().unwrap().count(), 1);
        apply(directory, &mut draft, Request::Reset, None).unwrap();
        assert!(load(directory).unwrap().is_none());
        assert_eq!(directory.read_dir().unwrap().count(), 0);
    }

    #[test]
    fn image_validation_and_reencoding_exclude_metadata() {
        let src = RgbaImage::from_pixel(4, 4, Rgba([255, 0, 0, 255]));
        let mut input = Vec::new();
        let mut encoder = PngEncoder::new(&mut input);
        encoder
            .set_icc_profile(b"synthetic private metadata".to_vec())
            .unwrap();
        encoder
            .write_image(src.as_raw(), 4, 4, ExtendedColorType::Rgba8)
            .unwrap();
        assert!(input.windows(4).any(|field| field == b"iCCP"));
        let image = decode(&input, None, 4, 16).unwrap();
        let mut output = Vec::new();
        png(&image, &mut output).unwrap();
        assert!(!output.windows(4).any(|field| field == b"iCCP"));
        assert!(decode(&input, None, 3, 16).is_err());
        assert!(decode(&input, None, 4, 15).is_err());
        assert!(decode(b"<svg/>", None, 4, 16).is_err());
    }

    #[test]
    fn renderer_request_rejects_paths_bytes_and_unknown_crop_fields() {
        use serde_json::json;
        for request in [
            json!({"kind":"pick","path":"synthetic.png"}),
            json!({"kind":"save","token":"a","crop":{"x":0,"y":0,"edge":1,"path":"a"}}),
            json!({"kind":"save","token":"a","crop":{"x":0,"y":0,"edge":1},"image":"bytes"}),
        ] {
            assert!(serde_json::from_value::<Request>(request).is_err());
        }
    }
}
