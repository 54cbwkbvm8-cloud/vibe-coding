fn main() {
    let commands = &[
        "ai_start",
        "ai_cancel",
        "ai_status",
        "ai_save_key",
        "ai_settings",
        "chat_history",
        "appearance_preferences",
        "profile_avatar",
        "attachment_manage",
        "window_policy",
        "window_options",
        "pet_demo",
    ];
    let manifest = tauri_build::AppManifest::new().commands(commands);
    let mut attributes = tauri_build::Attributes::new().app_manifest(manifest);
    if std::env::var("CARGO_CFG_TARGET_OS").as_deref() == Ok("windows") {
        attributes = attributes
            .windows_attributes(tauri_build::WindowsAttributes::new().window_icon_path("app.ico"));
    }
    tauri_build::try_build(attributes)
        .expect("Naiwa application permission or resource configuration failed");
}
