use crate::{error::Error, exit_application, Shutdown};
use serde::{Deserialize, Serialize};
use std::sync::atomic::{AtomicBool, Ordering};
use tauri::{
    menu::{Menu, MenuItem},
    tray::TrayIconBuilder,
    App, AppHandle, LogicalSize, Manager, PhysicalPosition, PhysicalSize, State, WebviewWindow,
    WindowEvent,
};
use tauri_plugin_global_shortcut::{Code, GlobalShortcutExt, Modifiers, Shortcut, ShortcutState};

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn window_mutations_are_rejected_after_shutdown_begins() {
        let shutdown = Shutdown::default();
        assert!(allow_window_mutation(&shutdown).is_ok());
        assert!(shutdown.begin());
        assert!(matches!(
            allow_window_mutation(&shutdown),
            Err(Error::Cancelled)
        ));
    }
}

#[derive(Default)]
pub struct Policies {
    passive: AtomicBool,
    hotkey: AtomicBool,
    compact: AtomicBool,
}

#[derive(Deserialize)]
#[serde(rename_all = "snake_case")]
pub enum Operation {
    Topmost,
    Passive,
    Compact,
    Activate,
    Shortcut,
}

#[derive(Serialize)]
pub struct Options {
    passive: bool,
    hotkey: bool,
    topmost: bool,
    compact: bool,
}

#[tauri::command]
pub fn window_options(window: WebviewWindow, policies: State<'_, Policies>) -> Options {
    Options {
        passive: policies.passive.load(Ordering::Relaxed),
        hotkey: policies.hotkey.load(Ordering::Relaxed),
        compact: policies.compact.load(Ordering::Relaxed),
        topmost: window.is_always_on_top().unwrap_or(false),
    }
}

#[tauri::command]
pub fn window_policy(
    window: WebviewWindow,
    operation: Operation,
    enabled: bool,
) -> Result<(), Error> {
    let app = window.app_handle();
    allow_window_mutation(&app.state::<Shutdown>())?;
    match operation {
        Operation::Topmost => window.set_always_on_top(enabled).map_err(|_| Error::Io),
        Operation::Compact => {
            if window.is_maximized().map_err(|_| Error::Io)? {
                window.unmaximize().map_err(|_| Error::Io)?;
            }
            let (w, h) = if enabled { (480., 475.) } else { (1000., 700.) };
            resize(&window, w, h).map_err(|_| Error::Io)?;
            window
                .state::<Policies>()
                .compact
                .store(enabled, Ordering::Relaxed);
            Ok(())
        }
        Operation::Passive => set_passive(&window, enabled),
        Operation::Activate => {
            set_passive(&window, false)?;
            window.set_focus().map_err(|_| Error::Io)
        }
        Operation::Shortcut => configure_shortcut(app, enabled),
    }
}

fn allow_window_mutation(shutdown: &Shutdown) -> Result<(), Error> {
    if shutdown.started() {
        Err(Error::Cancelled)
    } else {
        Ok(())
    }
}

fn set_passive(window: &WebviewWindow, passive: bool) -> Result<(), Error> {
    // Let the window runtime own both focusability and visibility. Native
    // ShowWindow calls would leave Tao's VISIBLE flag stale until a style change.
    window.set_focusable(!passive).map_err(|_| Error::Io)?;
    window
        .state::<Policies>()
        .passive
        .store(passive, Ordering::Relaxed);
    Ok(())
}

pub fn show(app: &AppHandle, explicit: bool) {
    if allow_window_mutation(&app.state::<Shutdown>()).is_err() {
        return;
    }
    let Some(window) = app.get_webview_window("main") else {
        return;
    };
    if !explicit && app.state::<Policies>().passive.load(Ordering::Relaxed) {
        let _ = window.show();
        return;
    }
    if explicit && set_passive(&window, false).is_err() {
        return;
    }
    let _ = window.unminimize();
    let _ = window.show();
    let _ = window.set_focus();
}

fn configure_shortcut(app: &AppHandle, on: bool) -> Result<(), Error> {
    let state = app.state::<Policies>();
    if state.hotkey.load(Ordering::Relaxed) == on {
        return Ok(());
    }
    let shortcut = Shortcut::new(Some(Modifiers::CONTROL | Modifiers::ALT), Code::F10);
    let action = if on {
        app.global_shortcut()
            .on_shortcut(shortcut, |app, _, event| {
                if event.state() != ShortcutState::Pressed
                    || allow_window_mutation(&app.state::<Shutdown>()).is_err()
                {
                    return;
                }
                let Some(window) = app.get_webview_window("main") else {
                    return;
                };
                if window.is_visible().unwrap_or(false) && !window.is_minimized().unwrap_or(false) {
                    let _ = window.hide();
                } else {
                    show(app, false);
                }
            })
    } else {
        app.global_shortcut().unregister(shortcut)
    };
    action.map_err(|_| if on { Error::Busy } else { Error::Io })?;
    state.hotkey.store(on, Ordering::Relaxed);
    Ok(())
}

pub fn setup(app: &App) -> Result<(), Box<dyn std::error::Error>> {
    let window = app
        .get_webview_window("main")
        .ok_or("missing main window")?;
    restore(&window)?;
    let copied = window.clone();
    window.on_window_event(move |event| {
        if let WindowEvent::CloseRequested { api, .. } = event {
            api.prevent_close();
            if allow_window_mutation(&copied.state::<Shutdown>()).is_ok() {
                remember(&copied);
                let _ = copied.hide();
            }
        }
    });
    let show_item = MenuItem::with_id(app, "show", "显示窗口", true, None::<&str>)?;
    let hide_item = MenuItem::with_id(app, "hide", "隐藏窗口", true, None::<&str>)?;
    let quit_item = MenuItem::with_id(app, "quit", "退出奶蛙", true, None::<&str>)?;
    let menu = Menu::with_items(app, &[&show_item, &hide_item, &quit_item])?;
    let icon = app
        .default_window_icon()
        .cloned()
        .ok_or("missing application icon")?;
    TrayIconBuilder::with_id("m1-tray")
        .icon(icon)
        .tooltip("奶蛙的荣光 M1")
        .menu(&menu)
        .show_menu_on_left_click(false)
        .on_menu_event(|app, event| match event.id.as_ref() {
            "show" => show(app, true),
            "hide" if allow_window_mutation(&app.state::<Shutdown>()).is_ok() => {
                if let Some(w) = app.get_webview_window("main") {
                    let _ = w.hide();
                }
            }
            "quit" => exit_application(app),
            _ => {}
        })
        .on_tray_icon_event(|tray, event| {
            if matches!(
                event,
                tauri::tray::TrayIconEvent::Click {
                    button: tauri::tray::MouseButton::Left,
                    button_state: tauri::tray::MouseButtonState::Up,
                    ..
                }
            ) {
                show(tray.app_handle(), true);
            }
        })
        .build(app)?;
    // Startup remains usable if Windows reports a shortcut conflict. Settings can retry explicitly.
    let _ = configure_shortcut(app.handle(), true);
    window.show()?;
    Ok(())
}

#[derive(Deserialize, Serialize)]
#[serde(deny_unknown_fields)]
struct Position {
    x: i32,
    y: i32,
    width: u32,
    height: u32,
}

fn position_path(window: &WebviewWindow) -> Option<std::path::PathBuf> {
    let root = std::path::PathBuf::from(std::env::var_os("LOCALAPPDATA")?);
    root.is_absolute().then(|| {
        root.join(&window.config().identifier)
            .join("m1-window.json")
    })
}

pub fn remember(window: &WebviewWindow) {
    if window.is_maximized().unwrap_or(true) || window.is_minimized().unwrap_or(true) {
        return;
    }
    let (Some(path), Ok(position), Ok(size)) = (
        position_path(window),
        window.outer_position(),
        window.inner_size(),
    ) else {
        return;
    };
    let saved = Position {
        x: position.x,
        y: position.y,
        width: size.width,
        height: size.height,
    };
    let Ok(data) = serde_json::to_vec(&saved) else {
        return;
    };
    if let Some(parent) = path.parent() {
        let _ = std::fs::create_dir_all(parent).and_then(|()| std::fs::write(path, data));
    }
}

fn restore(window: &WebviewWindow) -> tauri::Result<()> {
    let saved: Option<Position> = position_path(window).and_then(|path| {
        let file = std::fs::File::open(path).ok()?;
        if file.metadata().ok()?.len() > 1024 {
            return None;
        }
        serde_json::from_reader(file).ok()
    });
    if let Some(saved) = saved {
        let monitor = window.monitor_from_point(f64::from(saved.x), f64::from(saved.y))?;
        if let Some(monitor) = monitor {
            let area = monitor.work_area();
            let minimum = LogicalSize::new(460.0, 400.0).to_physical::<u32>(monitor.scale_factor());
            let width = saved
                .width
                .clamp(minimum.width.min(area.size.width), area.size.width);
            let height = saved
                .height
                .clamp(minimum.height.min(area.size.height), area.size.height);
            let x = saved.x.clamp(
                area.position.x,
                area.position
                    .x
                    .saturating_add((area.size.width - width) as i32),
            );
            let y = saved.y.clamp(
                area.position.y,
                area.position
                    .y
                    .saturating_add((area.size.height - height) as i32),
            );
            window.set_size(PhysicalSize::new(width, height))?;
            return window.set_position(PhysicalPosition::new(x, y));
        }
    }
    resize(window, 1000.0, 700.0)
}

fn resize(window: &WebviewWindow, width: f64, height: f64) -> tauri::Result<()> {
    if let Some(monitor) = window.current_monitor()?.or(window.primary_monitor()?) {
        let area = monitor.work_area();
        let margin = (12.0 * monitor.scale_factor()) as u32;
        let desired = LogicalSize::new(width, height).to_physical::<u32>(monitor.scale_factor());
        let width = desired
            .width
            .min(area.size.width.saturating_sub(margin * 2));
        let height = desired
            .height
            .min(area.size.height.saturating_sub(margin * 2));
        window.set_size(PhysicalSize::new(width, height))?;
        return window.set_position(PhysicalPosition::new(
            area.position.x + ((area.size.width - width) / 2) as i32,
            area.position.y + ((area.size.height - height) / 2) as i32,
        ));
    }
    window.set_size(LogicalSize::new(width, height))
}
