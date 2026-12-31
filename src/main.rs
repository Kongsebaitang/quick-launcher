#![cfg_attr(not(debug_assertions), windows_subsystem = "windows")]
//! 一键启动器
//! 只保留三件事：分组管理、一键启动、拖放添加。配置沿用
//! `%APPDATA%\QuickLauncher\config.json`（version 3，与旧版互通）。

mod drop;
mod icon_data;

use eframe::egui;
use serde::{Deserialize, Serialize};
use std::path::PathBuf;
use std::sync::Arc;

// ---------------- 配色（朱砂账本） ----------------
const BG: egui::Color32 = egui::Color32::from_rgb(0xf4, 0xf1, 0xea);
const CARD: egui::Color32 = egui::Color32::from_rgb(0xff, 0xff, 0xff);
const INK: egui::Color32 = egui::Color32::from_rgb(0x1d, 0x22, 0x2b);
const RED: egui::Color32 = egui::Color32::from_rgb(0xc8, 0x32, 0x3c);
const GOLD: egui::Color32 = egui::Color32::from_rgb(0xc4, 0x94, 0x30);
const GOLD_DEEP: egui::Color32 = egui::Color32::from_rgb(0x96, 0x70, 0x0f);
const GOLD_SOFT: egui::Color32 = egui::Color32::from_rgb(0xf7, 0xef, 0xdc);
const MUTED: egui::Color32 = egui::Color32::from_rgb(0x76, 0x7c, 0x88);
const LINE: egui::Color32 = egui::Color32::from_rgb(0xe4, 0xde, 0xd1);
const RED_SOFT: egui::Color32 = egui::Color32::from_rgb(0xf9, 0xe9, 0xea);

/// 窗口/任务栏图标：icon.ico 解码出的 64×64 RGBA
const ICON_RGBA: &[u8] = &icon_data::ICON64_RGBA;
const APP_VERSION: &str = env!("CARGO_PKG_VERSION");

// ---------------- 配置模型 ----------------
#[derive(Serialize, Deserialize, Clone, Default)]
#[serde(default)]
struct Item {
    name: String,
    path: String,
    #[serde(rename = "type")]
    kind: String,
}

#[derive(Serialize, Deserialize, Clone, Default)]
#[serde(default)]
struct Group {
    name: String,
    items: Vec<Item>,
}

#[derive(Serialize, Deserialize, Clone)]
#[serde(default)]
struct Settings {
    delay_ms: u32,
    minimize_on_launch: bool,
}

impl Default for Settings {
    fn default() -> Self {
        Self { delay_ms: 300, minimize_on_launch: true }
    }
}

#[derive(Serialize, Deserialize, Clone)]
#[serde(default)]
struct Config {
    version: u32,
    current_group: String,
    groups: Vec<Group>,
    settings: Settings,
}

impl Default for Config {
    fn default() -> Self {
        Self {
            version: 3,
            current_group: "默认分组".into(),
            groups: vec![Group { name: "默认分组".into(), items: Vec::new() }],
            settings: Settings::default(),
        }
    }
}

fn config_path() -> PathBuf {
    let dir = std::env::var_os("APPDATA")
        .map(|v| PathBuf::from(v).join("QuickLauncher"))
        .unwrap_or_else(|| PathBuf::from("QuickLauncher"));
    dir.join("config.json")
}

fn load() -> Config {
    let mut cfg: Config = std::fs::read(config_path())
        .ok()
        .and_then(|b| serde_json::from_slice(&b).ok())
        .unwrap_or_default();
    if cfg.groups.is_empty() {
        cfg.groups.push(Group { name: "默认分组".into(), items: Vec::new() });
    }
    if !cfg.groups.iter().any(|g| g.name == cfg.current_group) {
        cfg.current_group = cfg.groups[0].name.clone();
    }
    for g in cfg.groups.iter_mut() {
        if g.name.trim().is_empty() {
            g.name = "未命名分组".into();
        }
        for it in g.items.iter_mut() {
            if it.kind.is_empty() {
                it.kind = detect_kind(&it.path);
            }
            if it.name.is_empty() {
                it.name = guess_name(&it.path, &it.kind);
            }
        }
    }
    cfg
}

fn save(cfg: &Config) {
    let path = config_path();
    if let Some(dir) = path.parent() {
        let _ = std::fs::create_dir_all(dir);
    }
    if let Ok(text) = serde_json::to_string_pretty(cfg) {
        let tmp = path.with_extension("json.tmp");
        if std::fs::write(&tmp, text).is_ok() {
            let _ = std::fs::rename(&tmp, &path);
        }
    }
}

// ---------------- 平台动作 ----------------
fn is_url(s: &str) -> bool {
    let l = s.trim().to_ascii_lowercase();
    ["http://", "https://", "ftp://", "mailto:", "www."].iter().any(|p| l.starts_with(p))
}

fn detect_kind(path: &str) -> String {
    if is_url(path) {
        return "url".into();
    }
    let p = std::path::Path::new(path.trim());
    if p.is_dir() {
        return "folder".into();
    }
    let ext = p.extension().and_then(|e| e.to_str()).unwrap_or("").to_ascii_lowercase();
    match ext.as_str() {
        "exe" | "bat" | "cmd" | "com" | "lnk" | "msi" | "ps1" => "program".into(),
        "" if !p.exists() => "folder".into(),
        _ => "file".into(),
    }
}

fn guess_name(path: &str, kind: &str) -> String {
    let t = path.trim().trim_end_matches(['\\', '/']);
    if kind == "url" {
        return t.rsplit('/').next().filter(|s| !s.is_empty()).unwrap_or(t).to_string();
    }
    std::path::Path::new(t)
        .file_name()
        .and_then(|s| s.to_str())
        .unwrap_or(t)
        .to_string()
}

fn kind_label(kind: &str) -> &'static str {
    match kind {
        "program" => "程序",
        "folder" => "文件夹",
        "url" => "网址",
        _ => "文件",
    }
}

fn is_valid(path: &str) -> bool {
    if is_url(path) {
        let l = path.trim().to_ascii_lowercase();
        return l.starts_with("http") || l.starts_with("ftp") || l.starts_with("mailto");
    }
    std::path::Path::new(path.trim()).exists()
}

fn dedupe_key(path: &str) -> String {
    let mut s = path.trim().replace('/', "\\").to_ascii_lowercase();
    while s.len() > 3 && s.ends_with('\\') {
        s.pop();
    }
    s
}

fn shell_open(target: &str) -> Result<(), String> {
    use std::os::windows::ffi::OsStrExt;
    #[link(name = "shell32")]
    extern "system" {
        fn ShellExecuteW(
            hwnd: *mut core::ffi::c_void,
            op: *const u16,
            file: *const u16,
            params: *const u16,
            dir: *const u16,
            show: i32,
        ) -> *mut core::ffi::c_void;
    }
    #[link(name = "ole32")]
    extern "system" {
        fn CoInitializeEx(reserved: *mut core::ffi::c_void, coinit: u32) -> i32;
        fn CoUninitialize();
    }
    let wide = |s: &str| -> Vec<u16> {
        std::ffi::OsStr::new(s).encode_wide().chain(std::iter::once(0)).collect()
    };
    let (op, file) = (wide("open"), wide(target.trim()));
    // 启动线程可能未初始化 COM，ShellExecuteW 依赖它
    let hr = unsafe { CoInitializeEx(std::ptr::null_mut(), 0x2) };
    let rc = unsafe {
        ShellExecuteW(std::ptr::null_mut(), op.as_ptr(), file.as_ptr(), std::ptr::null(), std::ptr::null(), 1)
    } as isize;
    if hr >= 0 {
        unsafe { CoUninitialize() };
    }
    if rc > 32 {
        Ok(())
    } else {
        Err(format!("ShellExecuteW 返回 {}", rc))
    }
}

// ---------------- 字体与视觉 ----------------
fn serif() -> egui::FontFamily {
    egui::FontFamily::Name("serif".into())
}

fn install_fonts(ctx: &egui::Context) {
    let mut fonts = egui::FontDefinitions::default();
    let add = |fonts: &mut egui::FontDefinitions, key: &str, path: &str| -> bool {
        match std::fs::read(path) {
            Ok(bytes) => {
                fonts
                    .font_data
                    .insert(key.to_owned(), Arc::new(egui::FontData::from_owned(bytes)));
                true
            }
            Err(_) => false,
        }
    };
    let has_sans = add(&mut fonts, "msyh", r"C:\Windows\Fonts\msyh.ttc");
    if has_sans {
        for fam in [egui::FontFamily::Proportional, egui::FontFamily::Monospace] {
            fonts.families.entry(fam).or_default().insert(0, "msyh".into());
        }
    }
    let mut serif_list = Vec::new();
    if add(&mut fonts, "serif", r"C:\Windows\Fonts\NotoSerifSC-VF.ttf")
        || add(&mut fonts, "serif", r"C:\Windows\Fonts\simsun.ttc")
    {
        serif_list.push("serif".to_owned());
    }
    if has_sans {
        serif_list.push("msyh".to_owned());
    }
    fonts.families.insert(serif(), serif_list);
    ctx.set_fonts(fonts);

    ctx.all_styles_mut(|s| {
        let mut v = egui::Visuals::light();
        v.panel_fill = BG;
        v.window_fill = CARD;
        v.override_text_color = Some(INK);
        v.widgets.inactive.bg_fill = CARD;
        v.widgets.inactive.bg_stroke = egui::Stroke::new(1.0, LINE);
        v.widgets.hovered.bg_fill = GOLD_SOFT;
        v.widgets.hovered.bg_stroke = egui::Stroke::new(1.0, GOLD);
        v.widgets.active.bg_fill = RED_SOFT;
        v.widgets.active.bg_stroke = egui::Stroke::new(1.0, RED);
        s.visuals = v;
    });
}

fn chip(ui: &mut egui::Ui, text: &str, fg: egui::Color32, bg: egui::Color32) {
    let galley = ui
        .painter()
        .layout_no_wrap(text.to_owned(), egui::FontId::new(11.0, egui::FontFamily::Proportional), fg);
    let pad = egui::vec2(7.0, 3.0);
    let (rect, _) = ui.allocate_exact_size(galley.size() + pad * 2.0, egui::Sense::hover());
    ui.painter().rect_filled(rect, egui::CornerRadius::same(5), bg);
    ui.painter().galley(rect.min + pad, galley, fg);
}

fn card() -> egui::Frame {
    egui::Frame::new()
        .fill(CARD)
        .stroke(egui::Stroke::new(1.0, LINE))
        .corner_radius(egui::CornerRadius::same(9))
        .inner_margin(egui::Margin::symmetric(12, 9))
}

fn label(ui: &mut egui::Ui, text: impl Into<String>, size: f32, color: egui::Color32) {
    ui.add(egui::Label::new(egui::RichText::new(text.into()).size(size).color(color)).selectable(false));
}

// ---------------- 应用状态 ----------------
enum Act {
    SelectGroup(usize),
    NewGroup,
    DeleteGroup,
    Open(String),
    DeleteItem(usize),
    Launch,
}

struct App {
    cfg: Config,
    gsel: usize,
    status: String,
}

impl App {
    fn new(cc: &eframe::CreationContext<'_>) -> Self {
        install_fonts(&cc.egui_ctx);
        drop::install(&cc.egui_ctx);
        let cfg = load();
        let gsel = cfg.groups.iter().position(|g| g.name == cfg.current_group).unwrap_or(0);
        Self {
            cfg,
            gsel,
            status: "就绪：把程序、文件、文件夹拖进窗口即可添加到当前分组".into(),
        }
    }

    fn items(&self) -> &Vec<Item> {
        &self.cfg.groups[self.gsel].items
    }

    fn add_paths(&mut self, paths: Vec<String>) {
        let mut added = 0;
        let mut dup = 0;
        for raw in paths {
            let p = raw.trim().to_string();
            if p.is_empty() {
                continue;
            }
            let key = dedupe_key(&p);
            let cur = &mut self.cfg.groups[self.gsel].items;
            if cur.iter().any(|it| dedupe_key(&it.path) == key) {
                dup += 1;
                continue;
            }
            let kind = detect_kind(&p);
            let name = guess_name(&p, &kind);
            cur.push(Item { name, path: p, kind });
            added += 1;
        }
        if added > 0 {
            let group = self.cfg.groups[self.gsel].name.clone();
            self.status = format!("已添加 {} 项到「{}」", added, group);
            save(&self.cfg);
        } else if dup > 0 {
            self.status = format!("已在当前分组中，未重复添加（{} 项）", dup);
        }
    }

    fn start_launch(&mut self, ctx: &egui::Context) {
        let targets: Vec<String> = self
            .items()
            .iter()
            .filter(|it| is_valid(&it.path))
            .map(|it| it.path.clone())
            .collect();
        if targets.is_empty() {
            self.status = "当前分组没有可启动的有效项目".into();
            return;
        }
        let n = targets.len();
        // 每项独立线程同时发起 ShellExecute：点击即全部打开，不排队、不等间隔、不阻塞界面
        for path in targets {
            std::thread::spawn(move || {
                let _ = shell_open(&path);
            });
        }
        self.status = format!("已一键启动 {} 项", n);
        if self.cfg.settings.minimize_on_launch {
            ctx.send_viewport_cmd(egui::ViewportCommand::Minimized(true));
        }
    }

    fn apply(&mut self, ctx: &egui::Context, act: Act) {
        match act {
            Act::SelectGroup(i) => {
                self.gsel = i;
                self.cfg.current_group = self.cfg.groups[i].name.clone();
                save(&self.cfg);
            }
            Act::NewGroup => {
                let mut n = self.cfg.groups.len() + 1;
                while self.cfg.groups.iter().any(|g| g.name == format!("新分组 {}", n)) {
                    n += 1;
                }
                self.cfg.groups.push(Group { name: format!("新分组 {}", n), items: Vec::new() });
                self.gsel = self.cfg.groups.len() - 1;
                self.cfg.current_group = self.cfg.groups[self.gsel].name.clone();
                self.status = format!("已新建并切换到「{}」", self.cfg.current_group);
                save(&self.cfg);
            }
            Act::DeleteGroup => {
                if self.cfg.groups.len() <= 1 {
                    self.status = "至少保留一个分组".into();
                } else {
                    let old = self.cfg.groups.remove(self.gsel).name;
                    self.gsel = self.gsel.min(self.cfg.groups.len() - 1);
                    self.cfg.current_group = self.cfg.groups[self.gsel].name.clone();
                    self.status = format!("已删除分组「{}」", old);
                    save(&self.cfg);
                }
            }
            Act::Open(path) => {
                if let Err(e) = shell_open(&path) {
                    self.status = format!("打开失败：{}", e);
                }
            }
            Act::DeleteItem(i) => {
                if i < self.cfg.groups[self.gsel].items.len() {
                    let it = self.cfg.groups[self.gsel].items.remove(i);
                    self.status = format!("已删除「{}」", it.name);
                    save(&self.cfg);
                }
            }
            Act::Launch => self.start_launch(ctx),
        }
    }
}

// ---------------- 界面 ----------------
fn group_row(ui: &mut egui::Ui, idx: usize, g: &Group, selected: bool, acts: &mut Vec<Act>) {
    let frame = egui::Frame::new()
        .fill(if selected { CARD } else { BG })
        .stroke(egui::Stroke::new(1.0, if selected { GOLD } else { egui::Color32::TRANSPARENT }))
        .corner_radius(egui::CornerRadius::same(8))
        .inner_margin(egui::Margin::symmetric(10, 7));
    let resp = frame
        .show(ui, |ui| {
            ui.horizontal(|ui| {
                if selected {
                    let (r, _) = ui.allocate_exact_size(egui::vec2(3.0, 22.0), egui::Sense::hover());
                    ui.painter().rect_filled(r, egui::CornerRadius::same(2), RED);
                }
                ui.vertical(|ui| {
                    label(ui, &g.name, 14.5, INK);
                    label(ui, format!("{} 项", g.items.len()), 11.0, MUTED);
                });
            });
        })
        .response
        .interact(egui::Sense::click());
    if resp.clicked() {
        acts.push(Act::SelectGroup(idx));
    }
    ui.add_space(2.0);
}

fn item_row(ui: &mut egui::Ui, idx: usize, it: &Item, acts: &mut Vec<Act>) {
    let valid = is_valid(&it.path);
    // 注意：不要给整行卡片再叠加 interact(Sense::click())，否则整行热区会盖在
    // 「打开 / 删除」按钮之上，按钮点击被吞掉。行内交互只保留下方两个按钮。
    card().show(ui, |ui| {
            ui.horizontal(|ui| {
                chip(ui, kind_label(&it.kind), GOLD_DEEP, GOLD_SOFT);
                ui.vertical(|ui| {
                    ui.set_max_width((ui.available_width() - 120.0).max(120.0));
                    ui.add(
                        egui::Label::new(
                            egui::RichText::new(&it.name).size(14.5).color(if valid { INK } else { MUTED }),
                        )
                        .truncate()
                        .selectable(false),
                    );
                    ui.add(
                        egui::Label::new(egui::RichText::new(&it.path).size(11.0).color(MUTED))
                            .truncate()
                            .selectable(false),
                    );
                });
                ui.with_layout(egui::Layout::right_to_left(egui::Align::Center), |ui| {
                    if ui.button("删除").clicked() {
                        acts.push(Act::DeleteItem(idx));
                    }
                    if valid && ui.button("打开").clicked() {
                        acts.push(Act::Open(it.path.clone()));
                    }
                    if !valid {
                        chip(ui, "失效", RED, RED_SOFT);
                    }
                });
            });
        });
    ui.add_space(4.0);
}

impl eframe::App for App {
    fn ui(&mut self, ui: &mut egui::Ui, _frame: &mut eframe::Frame) {
        let ctx = ui.ctx().clone();
        // 拖入路径：OLE 队列为主，egui 原生为兜底
        let mut incoming = drop::take_queue();
        incoming.extend(ctx.input(|i| {
            i.raw
                .dropped_files
                .iter()
                .map(|f| f.path().to_string_lossy().into_owned())
                .filter(|s| !s.is_empty())
                .collect::<Vec<_>>()
        }));
        if !incoming.is_empty() {
            self.add_paths(incoming);
        }

        let group_name = self.cfg.groups[self.gsel].name.clone();
        let items = self.cfg.groups[self.gsel].items.clone();
        let groups = self.cfg.groups.clone();
        let mut acts = Vec::new();

        // 顶栏
        egui::Panel::top("top")
            .resizable(false)
            .exact_size(56.0)
            .frame(egui::Frame::new().fill(CARD).inner_margin(egui::Margin::symmetric(18, 12)))
            .show(ui, |ui| {
                ui.horizontal(|ui| {
                    label(ui, "一键启动器", 21.0, INK);
                    ui.add_space(4.0);
                    label(ui, "分组 · 一键启动 · 拖放添加", 12.0, MUTED);
                    ui.with_layout(egui::Layout::right_to_left(egui::Align::Center), |ui| {
                        let total: usize = groups.iter().map(|g| g.items.len()).sum();
                        label(ui, format!("{} 组 · {} 项", groups.len(), total), 12.0, MUTED);
                    });
                });
            });

        // 底栏
        egui::Panel::bottom("bottom")
            .resizable(false)
            .exact_size(30.0)
            .frame(egui::Frame::new().fill(CARD).inner_margin(egui::Margin::symmetric(18, 7)))
            .show(ui, |ui| {
                ui.horizontal(|ui| {
                    label(ui, &self.status, 12.0, MUTED);
                    ui.with_layout(egui::Layout::right_to_left(egui::Align::Center), |ui| {
                        label(ui, format!("v{} · 配置：%APPDATA%\\QuickLauncher\\config.json", APP_VERSION), 11.0, MUTED);
                    });
                });
            });

        // 左栏：分组
        egui::Panel::left("side")
            .resizable(false)
            .exact_size(186.0)
            .frame(egui::Frame::new().fill(BG).inner_margin(egui::Margin::symmetric(12, 12)))
            .show(ui, |ui| {
                label(ui, "分组", 12.0, MUTED);
                ui.add_space(4.0);
                egui::ScrollArea::vertical()
                    .auto_shrink([false, false])
                    .show(ui, |ui| {
                        for (i, g) in groups.iter().enumerate() {
                            group_row(ui, i, g, i == self.gsel, &mut acts);
                        }
                    });
                ui.with_layout(egui::Layout::bottom_up(egui::Align::Min), |ui| {
                    ui.horizontal(|ui| {
                        if ui.button("新建分组").clicked() {
                            acts.push(Act::NewGroup);
                        }
                        if ui.button("删除分组").clicked() {
                            acts.push(Act::DeleteGroup);
                        }
                    });
                });
            });

        // 主区：当前分组 + 启动项
        egui::CentralPanel::default()
            .frame(egui::Frame::new().fill(BG).inner_margin(egui::Margin::symmetric(16, 12)))
            .show(ui, |ui| {
                ui.horizontal(|ui| {
                    ui.vertical(|ui| {
                        label(ui, &group_name, 20.0, INK);
                        label(ui, format!("{} 个启动项 · 从资源管理器拖入即可添加", items.len()), 12.0, MUTED);
                    });
                    ui.with_layout(egui::Layout::right_to_left(egui::Align::Center), |ui| {
                        let can = items.iter().any(|it| is_valid(&it.path));
                        if ui
                            .add_enabled(
                                can,
                                egui::Button::new(
                                    egui::RichText::new("一键启动").size(14.5).color(egui::Color32::WHITE),
                                )
                                .fill(if can { RED } else { egui::Color32::from_rgb(0xd8, 0xa6, 0xa9) })
                                .min_size(egui::vec2(108.0, 34.0)),
                            )
                            .clicked()
                        {
                            acts.push(Act::Launch);
                        }
                    });
                });
                ui.add_space(10.0);
                if items.is_empty() {
                    label(ui, "当前分组还没有启动项", 15.0, MUTED);
                    ui.add_space(2.0);
                    label(ui, "把程序、文件、文件夹或快捷方式从资源管理器拖进这个窗口即可添加", 12.0, MUTED);
                } else {
                    egui::ScrollArea::vertical()
                        .auto_shrink([false, false])
                        .show(ui, |ui| {
                            for (i, it) in items.iter().enumerate() {
                                item_row(ui, i, it, &mut acts);
                            }
                        });
                }
            });

        // 拖入悬停提示
        let hovering = drop::hover() || ctx.input(|i| !i.raw.hovered_files.is_empty());
        if hovering {
            let inner = ctx.content_rect().shrink(8.0);
            let painter = ctx.layer_painter(egui::LayerId::new(
                egui::Order::Foreground,
                egui::Id::unique("drop_overlay"),
            ));
            painter.rect_filled(
                inner,
                egui::CornerRadius::same(14),
                egui::Color32::from_rgba_unmultiplied(0xc8, 0x32, 0x3c, 30),
            );
            let pts = vec![
                inner.left_top(),
                inner.right_top(),
                inner.right_bottom(),
                inner.left_bottom(),
                inner.left_top(),
            ];
            painter.add(egui::Shape::dashed_line(&pts, egui::Stroke::new(2.5, RED), 10.0, 7.0));
            let card = egui::Rect::from_center_size(inner.center(), egui::vec2(340.0, 96.0));
            painter.rect_filled(
                card,
                egui::CornerRadius::same(10),
                egui::Color32::from_rgba_unmultiplied(0xff, 0xff, 0xff, 240),
            );
            painter.rect_stroke(
                card,
                egui::CornerRadius::same(10),
                egui::Stroke::new(1.5, RED),
                egui::StrokeKind::Inside,
            );
            painter.text(
                card.center() - egui::vec2(0.0, 16.0),
                egui::Align2::CENTER_CENTER,
                "松开即可添加",
                egui::FontId::new(24.0, serif()),
                RED,
            );
            painter.text(
                card.center() + egui::vec2(0.0, 18.0),
                egui::Align2::CENTER_CENTER,
                format!("将添加到「{}」", group_name),
                egui::FontId::new(14.5, serif()),
                MUTED,
            );
        }

        for act in acts {
            self.apply(&ctx, act);
        }
    }
}

fn main() -> eframe::Result<()> {
    // UIPI：若被提权，拖放会被系统拦截；自动降权重启一次
    if drop::deelevate_if_needed() {
        return Ok(());
    }
    let options = eframe::NativeOptions {
        viewport: egui::ViewportBuilder::default()
            .with_inner_size([880.0, 600.0])
            .with_min_inner_size([720.0, 480.0])
            .with_drag_and_drop(true)
            .with_title("一键启动器")
            .with_icon(egui::IconData {
                rgba: ICON_RGBA.to_vec(),
                width: 64,
                height: 64,
            }),
        ..Default::default()
    };
    eframe::run_native(
        "一键启动器",
        options,
        Box::new(|cc| Ok(Box::new(App::new(cc)))),
    )
}
