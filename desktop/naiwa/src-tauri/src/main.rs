#![cfg_attr(all(not(debug_assertions), not(test)), windows_subsystem = "windows")]

mod error;
mod ipc;
#[cfg(windows)]
mod pet;
#[cfg(windows)]
mod pet_payload;
mod sidecar;
#[cfg(windows)]
mod window;

use error::Error;
use sidecar::{Chunk, Sidecar};
use tauri::{
    ipc::Channel,
    webview::{NewWindowResponse, WebviewWindowBuilder},
    Manager, State,
};

#[tauri::command]
async fn fixture_stream(
    service: State<'_, Sidecar>,
    id: u32,
    text: String,
    output: Channel<Chunk>,
) -> Result<(), Error> {
    service.stream(id, &text, output).await
}

#[tauri::command]
fn fixture_cancel(service: State<'_, Sidecar>, id: u32) {
    service.cancel(id);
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
fn exit_application(app: &tauri::AppHandle) {
    let app = app.clone();
    if let Some(window) = app.get_webview_window("main") {
        window::remember(&window);
        let _ = window.hide();
    }
    tauri::async_runtime::spawn(async move {
        let service = app.state::<Sidecar>();
        service.cancel_all();
        let _ = tokio::time::timeout(std::time::Duration::from_secs(2), async {
            while !service.idle() {
                tokio::time::sleep(std::time::Duration::from_millis(25)).await;
            }
        })
        .await;
        app.state::<pet::Pet>().stop().await;
        app.exit(0);
    });
}

fn main() {
    let builder = tauri::Builder::default().manage(Sidecar::default());
    #[cfg(windows)]
    let builder = builder
        .manage(window::Policies::default())
        .manage(pet::Pet::default())
        .plugin(tauri_plugin_single_instance::init(|app, _args, _cwd| {
            window::show(app, true);
        }))
        .plugin(tauri_plugin_global_shortcut::Builder::new().build())
        .invoke_handler(tauri::generate_handler![
            fixture_stream,
            fixture_cancel,
            window::window_policy,
            window::window_options,
            pet::pet_demo
        ]);
    #[cfg(not(windows))]
    let builder = builder.invoke_handler(tauri::generate_handler![fixture_stream, fixture_cancel]);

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
                        handle.state::<pet::Pet>().keep_alive().await;
                    }
                });
            }
            Ok(())
        })
        .run(tauri::generate_context!())
        .expect("M1 native shell could not start");
}

#[cfg(test)]
mod tests {
    use super::trusted_navigation;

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
