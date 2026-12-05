#![cfg_attr(all(not(debug_assertions), not(test)), windows_subsystem = "windows")]

mod ai_sidecar;
#[cfg(windows)]
mod attachments;
#[cfg(windows)]
mod avatar;
#[cfg(windows)]
mod child_job;
mod error;
#[cfg(windows)]
mod file_picker;
mod history;
mod ipc;
#[cfg(windows)]
mod pet;
#[cfg(windows)]
mod pet_payload;
mod sidecar;
mod ui_preferences;
#[cfg(windows)]
mod window;

use ai_sidecar::{
    AiService, Chunk, SettingsAction, SettingsData, SettingsError, Start, Status, Terminal,
};
use error::Error;
use tauri::{
    ipc::Channel,
    webview::{NewWindowResponse, WebviewWindowBuilder},
    Manager, State,
};

#[tauri::command]
async fn ai_start(
    service: State<'_, AiService>,
    _app: tauri::AppHandle,
    request: Start,
    output: Channel<Chunk>,
) -> Result<Terminal, Error> {
    #[cfg(windows)]
    let request = {
        let mut request = request;
        request.selected = _app
            .state::<attachments::AttachmentStore>()
            .take(&request.attachment_ids)?;
        request
    };
    #[cfg(not(windows))]
    if !request.attachment_ids.is_empty() {
        return Err(Error::BadInput);
    }
    service.start(request, output).await
}

#[tauri::command]
fn ai_cancel(service: State<'_, AiService>, id: u32, session: u32) {
    service.cancel(id, session);
}

#[tauri::command]
async fn ai_status(service: State<'_, AiService>) -> Result<Status, Error> {
    service.status().await
}

#[tauri::command]
async fn ai_save_key(service: State<'_, AiService>, key: String) -> Result<(), Error> {
    service.save_key(key).await
}

#[tauri::command]
async fn ai_settings(
    service: State<'_, AiService>,
    action: SettingsAction,
) -> Result<Option<SettingsData>, SettingsError> {
    service.settings(action).await
}

fn trusted_navigation(url: &tauri::Url) -> bool {
    if !url.username().is_empty() || url.password().is_some() {
        return false;
    }
    match (url.scheme(), url.host_str(), url.port()) {
        ("tauri", Some("localhost"), None) | ("http", Some("tauri.localhost"), None) => true,
        ("http", Some("127.0.0.1"), Some(1420)) => cfg!(debug_assertions),
        _ => false,
    }
}

#[cfg(windows)]
#[derive(Default)]
struct Shutdown(std::sync::atomic::AtomicBool);

#[cfg(windows)]
impl Shutdown {
    fn begin(&self) -> bool {
        !self.0.swap(true, std::sync::atomic::Ordering::AcqRel)
    }

    fn started(&self) -> bool {
        self.0.load(std::sync::atomic::Ordering::Acquire)
    }
}

#[cfg(windows)]
fn exit_application(app: &tauri::AppHandle) {
    if !app.state::<Shutdown>().begin() {
        return;
    }
    app.state::<AiService>().shutdown();
    let app = app.clone();
    if let Some(window) = app.get_webview_window("main") {
        window::remember(&window);
        let _ = window.hide();
    }
    tauri::async_runtime::spawn(async move {
        let service = app.state::<AiService>();
        let _ = tokio::time::timeout(std::time::Duration::from_secs(2), async {
            while !service.idle() {
                tokio::time::sleep(std::time::Duration::from_millis(25)).await;
            }
        })
        .await;
        app.state::<pet::Pet>().stop().await;
        if let Some(window) = app.get_webview_window("main") {
            let _ = window.destroy();
        }
        app.exit(0);
    });
}

fn main() {
    let builder = tauri::Builder::default()
        .manage(AiService::default())
        .manage(history::History::default())
        .manage(ui_preferences::UiPreferences::default());
    #[cfg(windows)]
    let builder = builder
        .manage(Shutdown::default())
        .manage(attachments::AttachmentStore::default())
        .manage(avatar::AvatarStore::default())
        .manage(window::Policies::default())
        .manage(pet::Pet::default())
        .plugin(tauri_plugin_single_instance::init(|app, _args, _cwd| {
            window::show(app, true);
        }))
        .plugin(tauri_plugin_global_shortcut::Builder::new().build())
        .invoke_handler(tauri::generate_handler![
            ai_start,
            ai_cancel,
            ai_status,
            ai_save_key,
            ai_settings,
            history::chat_history,
            ui_preferences::appearance_preferences,
            avatar::profile_avatar,
            attachments::attachment_manage,
            window::window_policy,
            window::window_options,
            pet::pet_demo
        ]);
    #[cfg(not(windows))]
    let builder = builder.invoke_handler(tauri::generate_handler![
        ai_start,
        ai_cancel,
        ai_status,
        ai_save_key,
        ai_settings,
        history::chat_history,
        ui_preferences::appearance_preferences
    ]);

    builder
        .setup(|app| {
            let window = WebviewWindowBuilder::from_config(app, &app.config().app.windows[0])?;
            #[cfg(windows)]
            let window = window.visible(false);
            window
                .on_navigation(trusted_navigation)
                .on_new_window(|_, _| NewWindowResponse::Deny)
                .on_download(|_, _| false)
                .build()?;
            #[cfg(windows)]
            {
                window::setup(app)?;
                let handle = app.handle().clone();
                tauri::async_runtime::spawn(async move {
                    loop {
                        tokio::time::sleep(std::time::Duration::from_secs(5)).await;
                        if handle.state::<Shutdown>().started() {
                            break;
                        }
                        handle.state::<pet::Pet>().keep_alive().await;
                    }
                });
            }
            Ok(())
        })
        .run(tauri::generate_context!())
        .expect("Naiwa native shell could not start");
}

#[cfg(test)]
mod tests {
    use super::trusted_navigation;

    #[cfg(windows)]
    #[test]
    fn shutdown_starts_once_even_with_competing_requests() {
        let state = super::Shutdown::default();
        std::thread::scope(|scope| {
            let contenders: Vec<_> = (0..8).map(|_| scope.spawn(|| state.begin())).collect();
            assert_eq!(
                contenders
                    .into_iter()
                    .map(|task| task.join().unwrap())
                    .filter(|started| *started)
                    .count(),
                1
            );
        });
        assert!(state.started());
    }

    #[test]
    fn excludes_external_privileged_and_ambiguous_origins() {
        for url in [
            "https://example.org",
            "http://tauri.localhost.evil.test",
            "http://tauri.localhost:8899",
            "http://a@tauri.localhost",
            "file:///C:/secrets.txt",
            "javascript:alert(1)",
        ] {
            assert!(!trusted_navigation(&url.parse().unwrap()), "{url}");
        }
        assert!(trusted_navigation(
            &"http://tauri.localhost/".parse().unwrap()
        ));
        assert_eq!(
            trusted_navigation(&"http://127.0.0.1:1420/".parse().unwrap()),
            cfg!(debug_assertions)
        );
    }
}
