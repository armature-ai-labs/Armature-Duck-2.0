// Armature Studio desktop shell: finds the duck on the network and shows Studio in one window.
// The duck still runs Studio, the agent and the API keys; this app is the single, reliable window.
#![cfg_attr(not(debug_assertions), windows_subsystem = "windows")]

use std::fs;
use std::io::{Read, Write};
use std::net::{TcpStream, ToSocketAddrs};
use std::path::PathBuf;
use std::time::Duration;

use tauri::menu::{Menu, MenuItem, PredefinedMenuItem, Submenu};
use tauri::{AppHandle, Manager, WebviewUrl, WebviewWindowBuilder};

const PORT: u16 = 8000;
const DEFAULT_HOSTS: [&str; 2] = ["duck-c4ef.local", "10.42.0.1"];
const DESKTOP_UA: &str = "Mozilla/5.0 (Macintosh) AppleWebKit/605.1.15 (KHTML, like Gecko) ArmatureStudioDesktop/0.1";
// Runs on every page load in the main window, including Studio served by the duck.
const INIT_SCRIPT: &str = "window.__ARMATURE_DESKTOP__ = true;";

fn host_file(app: &AppHandle) -> Option<PathBuf> {
    app.path().app_config_dir().ok().map(|d| d.join("robot-host.txt"))
}

fn valid_host(host: &str) -> bool {
    !host.is_empty()
        && host.len() <= 253
        && host.chars().all(|c| c.is_ascii_alphanumeric() || c == '.' || c == '-')
}

/// True when `host:8000` answers like Armature Studio (GET /api/session returns JSON with a duck or csrf field).
fn looks_like_studio(host: &str) -> bool {
    if !valid_host(host) {
        return false;
    }
    let Ok(mut addrs) = (host, PORT).to_socket_addrs() else { return false };
    let Some(addr) = addrs.next() else { return false };
    let Ok(mut stream) = TcpStream::connect_timeout(&addr, Duration::from_millis(1500)) else { return false };
    let _ = stream.set_read_timeout(Some(Duration::from_millis(2500)));
    let req = format!("GET /api/session HTTP/1.0\r\nHost: {host}:{PORT}\r\nAccept: application/json\r\n\r\n");
    if stream.write_all(req.as_bytes()).is_err() {
        return false;
    }
    let mut buf = Vec::new();
    let _ = stream.take(16384).read_to_end(&mut buf);
    let text = String::from_utf8_lossy(&buf);
    text.starts_with("HTTP/") && (text.contains("\"csrf\"") || text.contains("\"has_password\"") || text.contains("\"duck\""))
}

#[tauri::command]
fn probe_host(host: String) -> bool {
    looks_like_studio(host.trim())
}

#[tauri::command]
fn discover(app: AppHandle) -> Option<String> {
    let saved = host_file(&app).and_then(|p| fs::read_to_string(p).ok()).map(|s| s.trim().to_string());
    let mut candidates: Vec<String> = saved.into_iter().filter(|h| valid_host(h)).collect();
    candidates.extend(DEFAULT_HOSTS.iter().map(|h| h.to_string()));
    candidates.dedup();
    candidates.into_iter().find(|h| looks_like_studio(h))
}

#[tauri::command]
fn save_host(app: AppHandle, host: String) -> bool {
    let host = host.trim().to_string();
    if !valid_host(&host) {
        return false;
    }
    match host_file(&app) {
        Some(p) => {
            if let Some(dir) = p.parent() {
                let _ = fs::create_dir_all(dir);
            }
            fs::write(p, host).is_ok()
        }
        None => false,
    }
}

#[tauri::command]
fn open_studio(app: AppHandle, host: String) -> Result<(), String> {
    let host = host.trim().to_string();
    if !valid_host(&host) {
        return Err("Invalid robot address".into());
    }
    let url: tauri::Url = format!("http://{host}:{PORT}/").parse().map_err(|e| format!("{e}"))?;
    let win = app.get_webview_window("main").ok_or("Main window missing")?;
    win.navigate(url).map_err(|e| format!("{e}"))?;
    win.set_title(&format!("Armature Studio · {host}")).ok();
    Ok(())
}

fn show_connect_screen(app: &AppHandle) {
    if let Some(win) = app.get_webview_window("main") {
        if let Ok(url) = "tauri://localhost/index.html".parse() {
            let _ = win.navigate(url);
        }
        let _ = win.set_title("Armature Studio");
    }
}

fn main() {
    tauri::Builder::default()
        .plugin(tauri_plugin_single_instance::init(|app, _args, _cwd| {
            // A second launch focuses the existing window instead of opening another Studio.
            if let Some(win) = app.get_webview_window("main") {
                let _ = win.unminimize();
                let _ = win.set_focus();
            }
        }))
        .invoke_handler(tauri::generate_handler![discover, probe_host, save_host, open_studio])
        .setup(|app| {
            let handle = app.handle().clone();
            let switch = MenuItem::with_id(app, "switch-robot", "Switch Robot…", true, Some("CmdOrCtrl+Shift+K"))?;
            let reload = MenuItem::with_id(app, "reload", "Reload Studio", true, Some("CmdOrCtrl+R"))?;
            let app_menu = Submenu::with_items(app, "Armature Studio", true, &[
                &PredefinedMenuItem::about(app, None, None)?,
                &PredefinedMenuItem::separator(app)?,
                &switch,
                &reload,
                &PredefinedMenuItem::separator(app)?,
                &PredefinedMenuItem::quit(app, None)?,
            ])?;
            let edit_menu = Submenu::with_items(app, "Edit", true, &[
                &PredefinedMenuItem::undo(app, None)?,
                &PredefinedMenuItem::redo(app, None)?,
                &PredefinedMenuItem::separator(app)?,
                &PredefinedMenuItem::cut(app, None)?,
                &PredefinedMenuItem::copy(app, None)?,
                &PredefinedMenuItem::paste(app, None)?,
                &PredefinedMenuItem::select_all(app, None)?,
            ])?;
            app.set_menu(Menu::with_items(app, &[&app_menu, &edit_menu])?)?;
            app.on_menu_event(move |app, event| match event.id().as_ref() {
                "switch-robot" => show_connect_screen(app),
                "reload" => {
                    if let Some(win) = app.get_webview_window("main") {
                        let _ = win.eval("location.reload()");
                    }
                }
                _ => {}
            });

            WebviewWindowBuilder::new(&handle, "main", WebviewUrl::App("index.html".into()))
                .title("Armature Studio")
                .inner_size(1440.0, 900.0)
                .min_inner_size(960.0, 640.0)
                .user_agent(DESKTOP_UA)
                .initialization_script(INIT_SCRIPT)
                .build()?;
            Ok(())
        })
        .run(tauri::generate_context!())
        .expect("error while running Armature Studio");
}
