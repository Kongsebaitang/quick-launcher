//! 拖放：手写 OLE IDropTarget + 提权自动降权（UIPI 要求拖放双方完整性级别一致）。

#![allow(non_snake_case)]

use eframe::egui;
use std::os::raw::c_void;
use std::sync::atomic::{AtomicBool, AtomicIsize, Ordering};
use std::sync::{Mutex, OnceLock};
use windows_sys::Win32::Foundation::{CloseHandle, HANDLE, HWND, LPARAM, RECT};
use windows_sys::Win32::Security::{GetTokenInformation, TokenElevation, TOKEN_ELEVATION, TOKEN_QUERY};
use windows_sys::Win32::System::Ole::{OleInitialize, RegisterDragDrop, RevokeDragDrop};
use windows_sys::Win32::System::Threading::{GetCurrentProcess, GetCurrentThreadId, OpenProcessToken};
use windows_sys::Win32::UI::Shell::{DragQueryFileW, HDROP};
use windows_sys::Win32::UI::WindowsAndMessaging::{
    EnumThreadWindows, GetWindow, GetWindowRect, GW_OWNER, IsWindowVisible,
};

#[link(name = "ole32")]
extern "system" {
    fn ReleaseStgMedium(medium: *mut StgMedium);
}

const CF_HDROP: u16 = 15;
const DVASPECT_CONTENT: u32 = 1;
const TYMED_HGLOBAL: u32 = 1;
const DROPEFFECT_COPY: u32 = 1;
const DROPEFFECT_NONE: u32 = 0;
const S_OK: i32 = 0;
const E_NOINTERFACE: i32 = 0x8000_4002u32 as i32;
const E_POINTER: i32 = 0x8000_4003u32 as i32;

static QUEUE: Mutex<Vec<String>> = Mutex::new(Vec::new());
static HOVER: AtomicBool = AtomicBool::new(false);
static TARGET: AtomicIsize = AtomicIsize::new(0);
static CTX: OnceLock<egui::Context> = OnceLock::new();

// ---------------- OLE IDropTarget ----------------

#[repr(C)]
#[derive(Clone, Copy)]
struct Guid {
    d1: u32,
    d2: u16,
    d3: u16,
    d4: [u8; 8],
}

const IID_IUNKNOWN: Guid = Guid { d1: 0, d2: 0, d3: 0, d4: [0xC0, 0, 0, 0, 0, 0, 0, 0x46] };
const IID_IDROPTARGET: Guid = Guid { d1: 0x122, d2: 0, d3: 0, d4: [0xC0, 0, 0, 0, 0, 0, 0, 0x46] };

#[repr(C)]
#[derive(Clone, Copy)]
struct PointL {
    x: i32,
    y: i32,
}

#[repr(C)]
struct FormatEtc {
    cf: u16,
    ptd: *mut c_void,
    aspect: u32,
    lindex: i32,
    tymed: u32,
}

#[repr(C)]
struct StgMedium {
    tymed: u32,
    h: *mut c_void,
    unk: *mut c_void,
}

#[repr(C)]
struct DropTargetVtbl {
    query_interface: unsafe extern "system" fn(*mut c_void, *const Guid, *mut *mut c_void) -> i32,
    add_ref: unsafe extern "system" fn(*mut c_void) -> u32,
    release: unsafe extern "system" fn(*mut c_void) -> u32,
    drag_enter: unsafe extern "system" fn(*mut c_void, *mut c_void, u32, PointL, *mut u32) -> i32,
    drag_over: unsafe extern "system" fn(*mut c_void, u32, PointL, *mut u32) -> i32,
    drag_leave: unsafe extern "system" fn(*mut c_void) -> i32,
    drop: unsafe extern "system" fn(*mut c_void, *mut c_void, u32, PointL, *mut u32) -> i32,
}

#[repr(C)]
struct DropTargetObj {
    vtbl: *const DropTargetVtbl,
    refs: u32,
}

unsafe impl Sync for DropTargetObj {}
unsafe impl Send for DropTargetObj {}

static DROP_VTBL: DropTargetVtbl = DropTargetVtbl {
    query_interface: dt_query_interface,
    add_ref: dt_add_ref,
    release: dt_release,
    drag_enter: dt_drag_enter,
    drag_over: dt_drag_over,
    drag_leave: dt_drag_leave,
    drop: dt_drop,
};

static DROP_OBJ: DropTargetObj = DropTargetObj { vtbl: &DROP_VTBL, refs: 1 };

fn repaint() {
    if let Some(ctx) = CTX.get() {
        ctx.request_repaint();
    }
}

unsafe extern "system" fn dt_query_interface(
    this: *mut c_void,
    riid: *const Guid,
    out: *mut *mut c_void,
) -> i32 {
    if riid.is_null() || out.is_null() {
        return E_POINTER;
    }
    let id = unsafe { *riid };
    let same = |a: &Guid, b: &Guid| a.d1 == b.d1 && a.d2 == b.d2 && a.d3 == b.d3 && a.d4 == b.d4;
    if same(&id, &IID_IUNKNOWN) || same(&id, &IID_IDROPTARGET) {
        unsafe { *out = this };
        S_OK
    } else {
        unsafe { *out = std::ptr::null_mut() };
        E_NOINTERFACE
    }
}

unsafe extern "system" fn dt_add_ref(_this: *mut c_void) -> u32 {
    2
}
unsafe extern "system" fn dt_release(_this: *mut c_void) -> u32 {
    1
}

unsafe extern "system" fn dt_drag_enter(
    _this: *mut c_void,
    data: *mut c_void,
    _keys: u32,
    _pt: PointL,
    effect: *mut u32,
) -> i32 {
    let has = unsafe { has_hdrop(data) };
    if has {
        HOVER.store(true, Ordering::SeqCst);
        repaint();
    }
    if !effect.is_null() {
        unsafe { *effect = if has { DROPEFFECT_COPY } else { DROPEFFECT_NONE } };
    }
    S_OK
}

unsafe extern "system" fn dt_drag_over(
    _this: *mut c_void,
    _keys: u32,
    _pt: PointL,
    effect: *mut u32,
) -> i32 {
    HOVER.store(true, Ordering::SeqCst);
    if !effect.is_null() {
        unsafe { *effect = DROPEFFECT_COPY };
    }
    repaint();
    S_OK
}

unsafe extern "system" fn dt_drag_leave(_this: *mut c_void) -> i32 {
    HOVER.store(false, Ordering::SeqCst);
    repaint();
    S_OK
}

unsafe extern "system" fn dt_drop(
    _this: *mut c_void,
    data: *mut c_void,
    _keys: u32,
    _pt: PointL,
    effect: *mut u32,
) -> i32 {
    HOVER.store(false, Ordering::SeqCst);
    let paths = unsafe { drop_paths(data) };
    if !paths.is_empty() {
        if let Ok(mut q) = QUEUE.lock() {
            q.extend(paths);
        }
    }
    if !effect.is_null() {
        unsafe { *effect = DROPEFFECT_COPY };
    }
    repaint();
    S_OK
}

fn hdrop_format() -> FormatEtc {
    FormatEtc {
        cf: CF_HDROP,
        ptd: std::ptr::null_mut(),
        aspect: DVASPECT_CONTENT,
        lindex: -1,
        tymed: TYMED_HGLOBAL,
    }
}

/// IDataObject::QueryGetData（vtable 第 6 槽）是否支持 CF_HDROP
unsafe fn has_hdrop(data: *mut c_void) -> bool {
    if data.is_null() {
        return false;
    }
    let vtbl = unsafe { *(data as *const *const usize) };
    if vtbl.is_null() {
        return false;
    }
    let f: unsafe extern "system" fn(*mut c_void, *const FormatEtc) -> i32 =
        unsafe { std::mem::transmute(*vtbl.add(5)) };
    f(data, &hdrop_format()) >= 0
}

/// IDataObject::GetData（vtable 第 4 槽）取 CF_HDROP 并释放 medium
unsafe fn drop_paths(data: *mut c_void) -> Vec<String> {
    if data.is_null() {
        return Vec::new();
    }
    let vtbl = unsafe { *(data as *const *const usize) };
    if vtbl.is_null() {
        return Vec::new();
    }
    let f: unsafe extern "system" fn(*mut c_void, *const FormatEtc, *mut StgMedium) -> i32 =
        unsafe { std::mem::transmute(*vtbl.add(3)) };
    let mut med = StgMedium { tymed: 0, h: std::ptr::null_mut(), unk: std::ptr::null_mut() };
    if unsafe { f(data, &hdrop_format(), &mut med) } < 0 {
        return Vec::new();
    }
    let paths = unsafe { read_hdrop(med.h as HDROP) };
    unsafe { ReleaseStgMedium(&mut med) };
    paths
}

unsafe fn read_hdrop(hdrop: HDROP) -> Vec<String> {
    if hdrop.is_null() {
        return Vec::new();
    }
    let count = unsafe { DragQueryFileW(hdrop, 0xFFFF_FFFF, std::ptr::null_mut(), 0) };
    let mut out = Vec::new();
    for i in 0..count {
        let len = unsafe { DragQueryFileW(hdrop, i, std::ptr::null_mut(), 0) };
        if len == 0 {
            continue;
        }
        let mut buf: Vec<u16> = vec![0; (len + 1) as usize];
        let got = unsafe { DragQueryFileW(hdrop, i, buf.as_mut_ptr(), len + 1) };
        if got > 0 {
            buf.truncate(got as usize);
            out.push(String::from_utf16_lossy(&buf));
        }
    }
    out
}

// ---------------- 安装到窗口 ----------------

unsafe extern "system" fn find_top(hwnd: HWND, lparam: LPARAM) -> i32 {
    let out = unsafe { &mut *(lparam as *mut Vec<HWND>) };
    if unsafe { IsWindowVisible(hwnd) } != 0 && unsafe { GetWindow(hwnd, GW_OWNER) }.is_null() {
        out.push(hwnd);
    }
    1
}

/// 取本线程面积最大的可见顶层窗口（即 eframe 主窗口）
fn locate_window() -> Option<HWND> {
    let mut list: Vec<HWND> = Vec::new();
    unsafe {
        EnumThreadWindows(
            GetCurrentThreadId(),
            Some(find_top),
            &mut list as *mut Vec<HWND> as LPARAM,
        );
    }
    let mut best: Option<(HWND, i64)> = None;
    for h in list {
        let mut rc = RECT { left: 0, top: 0, right: 0, bottom: 0 };
        if unsafe { GetWindowRect(h, &mut rc) } == 0 {
            continue;
        }
        let area = (rc.right - rc.left) as i64 * (rc.bottom - rc.top) as i64;
        if area > 0 && best.map(|(_, a)| area > a).unwrap_or(true) {
            best = Some((h, area));
        }
    }
    best.map(|(h, _)| h)
}

/// 在 eframe 窗口上注册 OLE IDropTarget（替换 winit 自带的拖放目标）
pub fn install(ctx: &egui::Context) {
    let _ = CTX.set(ctx.clone());
    let Some(hwnd) = locate_window() else { return };
    TARGET.store(hwnd as isize, Ordering::SeqCst);
    unsafe {
        OleInitialize(std::ptr::null());
        RevokeDragDrop(hwnd);
        RegisterDragDrop(hwnd, &DROP_OBJ as *const DropTargetObj as *mut c_void);
    }
}

/// 取走本轮拖入的路径
pub fn take_queue() -> Vec<String> {
    match QUEUE.lock() {
        Ok(mut q) => q.drain(..).collect(),
        Err(_) => Vec::new(),
    }
}

/// 当前是否有文件悬停在窗口上
pub fn hover() -> bool {
    HOVER.load(Ordering::SeqCst)
}

// ---------------- 提权自动降权 ----------------

fn is_elevated() -> bool {
    unsafe {
        let mut tok: HANDLE = std::ptr::null_mut();
        if OpenProcessToken(GetCurrentProcess(), TOKEN_QUERY, &mut tok) == 0 {
            return false;
        }
        let mut elev = TOKEN_ELEVATION { TokenIsElevated: 0 };
        let mut ret: u32 = 0;
        let ok = GetTokenInformation(
            tok,
            TokenElevation,
            &mut elev as *mut TOKEN_ELEVATION as *mut c_void,
            4,
            &mut ret,
        );
        CloseHandle(tok);
        ok != 0 && elev.TokenIsElevated != 0
    }
}

/// UIPI：低完整性（资源管理器）不能向高完整性窗口投递拖放。
/// 若自身被提权，经 explorer.exe 以普通权限重启自己后退出。
pub fn deelevate_if_needed() -> bool {
    if !is_elevated() || std::env::var("QL_NO_DEELEVATE").is_ok() {
        return false;
    }
    if std::env::var("QL_RELAUNCHED").is_ok() {
        return false;
    }
    let Ok(exe) = std::env::current_exe() else { return false };
    match std::process::Command::new("explorer.exe")
        .env("QL_RELAUNCHED", "1")
        .arg(&exe)
        .spawn()
    {
        Ok(_) => true,
        Err(_) => false,
    }
}
