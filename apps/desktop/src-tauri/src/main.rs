// 教师工作台桌面壳：只负责窗口。
//
// 业务页面由 DSH 的 Web 工作区渲染，壳不实现第二套 UI，也不做审批、模型或数据访问
// （ADR-0013 D2）。启动器把带 token 的工作台地址写进 `<data>/web-url.txt`，壳轮询
// 该文件后导航；也可以用 EDU_WEB_URL 直接指定（开发期）。

use std::env;
use std::fs;
use std::path::PathBuf;
use std::thread;
use std::time::Duration;

use tauri::{AppHandle, Manager, WebviewUrl, WebviewWindowBuilder};

fn url_file() -> PathBuf {
    if let Ok(dir) = env::var("EDU_DATA_DIR") {
        return PathBuf::from(dir).join("web-url.txt");
    }
    env::current_exe()
        .ok()
        .and_then(|exe| exe.parent().and_then(|p| p.parent()).map(|p| p.join("data").join("web-url.txt")))
        .unwrap_or_else(|| PathBuf::from("web-url.txt"))
}

#[cfg(windows)]
fn apply_window_region(window: &tauri::WebviewWindow) {
    use windows_sys::Win32::Foundation::RECT;
    use windows_sys::Win32::Graphics::Gdi::{CreateRectRgn, CreateRoundRectRgn, SetWindowRgn};
    use windows_sys::Win32::UI::WindowsAndMessaging::GetWindowRect;

    let Ok(hwnd) = window.hwnd() else { return };
    let mut rect = RECT { left: 0, top: 0, right: 0, bottom: 0 };
    if unsafe { GetWindowRect(hwnd.0, &mut rect) } == 0 {
        return;
    }
    let width = rect.right - rect.left;
    let height = rect.bottom - rect.top;
    let scale = window.scale_factor().unwrap_or(1.0);
    let diameter = (64.0 * scale).round() as i32;
    let region = if window.is_maximized().unwrap_or(false) {
        unsafe { CreateRectRgn(0, 0, width + 1, height + 1) }
    } else {
        unsafe { CreateRoundRectRgn(0, 0, width + 1, height + 1, diameter, diameter) }
    };
    if !region.is_null() {
        unsafe { SetWindowRgn(hwnd.0, region, 1) };
    }
}

fn open_window(app: &AppHandle, url: String) {
    let parsed = match tauri::Url::parse(&url) {
        Ok(value) => value,
        Err(_) => return,
    };
    let window = WebviewWindowBuilder::new(app, "main", WebviewUrl::External(parsed))
        .title("meansfuture HARNESS")
        .inner_size(1280.0, 860.0)
        .min_inner_size(960.0, 640.0)
        .decorations(false)
        .shadow(false)
        .build();
    #[cfg(windows)]
    if let Ok(window) = window {
        apply_window_region(&window);
        let handle = window.clone();
        window.on_window_event(move |event| {
            if matches!(event, tauri::WindowEvent::Resized(_)) {
                apply_window_region(&handle);
            }
        });
    }
}

fn main() {
    tauri::Builder::default()
        .setup(|app| {
            let handle = app.handle().clone();
            if let Some(url) = env::var("EDU_WEB_URL").ok().filter(|value| value.trim().starts_with("http")) {
                open_window(&handle, url);
                return Ok(());
            }

            // 先等本地登录页的端口起来，再打开登录页；登录成功后页面自己跳到工作台。
            if let Some(login) = env::var("EDU_LOGIN_URL").ok().filter(|value| value.trim().starts_with("http")) {
                let target = handle.clone();
                thread::spawn(move || {
                    let hostport = login
                        .trim_start_matches("http://")
                        .split('/')
                        .next()
                        .unwrap_or("127.0.0.1:8812")
                        .to_string();
                    for _ in 0..120 {
                        if std::net::TcpStream::connect(&hostport).is_ok() {
                            let window = target.clone();
                            let url = login.clone();
                            let _ = target.run_on_main_thread(move || open_window(&window, url));
                            return;
                        }
                        thread::sleep(Duration::from_millis(500));
                    }
                });
                return Ok(());
            }

            // 启动器与壳并行启动：最多等 120 秒拿到地址，拿不到就保持空白窗口，
            // 由用户看启动器终端里的错误（不在壳里猜测原因）。
            let file = url_file();
            thread::spawn(move || {
                for _ in 0..240 {
                    if let Ok(text) = fs::read_to_string(&file) {
                        let url = text.trim().to_string();
                        if url.starts_with("http") {
                            let target = handle.clone();
                            let _ = handle.run_on_main_thread(move || open_window(&target, url));
                            return;
                        }
                    }
                    thread::sleep(Duration::from_millis(500));
                }
            });
            Ok(())
        })
        .run(tauri::generate_context!())
        .expect("桌面壳启动失败");
}
