# -*- coding: utf-8 -*-
"""生成《操作系统》综合实验汇报 PPT（18+1 页，按 docs/09-PPT大纲.md）。
图片证据尽量复用 docs/ 下已验证截图；需要现场补采的图片留白并附操作说明。
"""
import os
from pptx import Presentation
from pptx.util import Inches, Pt
from pptx.dml.color import RGBColor
from pptx.enum.text import PP_ALIGN, MSO_ANCHOR
from pptx.chart.data import CategoryChartData
from pptx.enum.chart import XL_CHART_TYPE, XL_LEGEND_POSITION
from pptx.oxml.ns import qn

ROOT = r"D:\android_AI_facial_recognition"
DOCS = os.path.join(ROOT, "docs")
OUT = os.path.join(DOCS, "实验汇报.pptx")

FONT = "Microsoft YaHei"
NAVY = "0F2438"
NAVY2 = "1C3D59"
TEAL = "1FA192"
TEAL_L = "E3F4F1"
ORANGE = "E07B1A"
ORANGE_L = "FDF1E3"
BG = "F5F8FB"
TEXT = "1F2D3A"
MUTED = "5A6B7B"
WHITE = "FFFFFF"
LINE = "D8E0E8"
GRAY_L = "EEF2F6"
RED = "C93B3B"

SW, SH = 13.333, 7.5

prs = Presentation()
prs.slide_width = Inches(SW)
prs.slide_height = Inches(SH)
BLANK = prs.slide_layouts[6]

PAGE = 1


def rgb(h):
    return RGBColor.from_string(h)


def set_font(run, size=14, bold=False, color=TEXT, name=FONT, italic=False):
    f = run.font
    f.size = Pt(size)
    f.bold = bold
    f.italic = italic
    f.name = name
    f.color.rgb = rgb(color)
    rPr = run._r.get_or_add_rPr()
    ea = rPr.find(qn("a:ea"))
    if ea is None:
        ea = rPr.makeelement(qn("a:ea"), {})
        rPr.append(ea)
    ea.set("typeface", name)


def add_text(slide, x, y, w, h, text, size=14, bold=False, color=TEXT, align=PP_ALIGN.LEFT,
             anchor=MSO_ANCHOR.TOP, name=FONT, line_spacing=1.1, italic=False):
    tb = slide.shapes.add_textbox(Inches(x), Inches(y), Inches(w), Inches(h))
    tf = tb.text_frame
    tf.word_wrap = True
    tf.margin_left = tf.margin_right = 0
    tf.margin_top = tf.margin_bottom = 0
    tf.vertical_anchor = anchor
    p = tf.paragraphs[0]
    p.alignment = align
    p.line_spacing = line_spacing
    run = p.add_run()
    run.text = text
    set_font(run, size=size, bold=bold, color=color, name=name, italic=italic)
    return tb


def add_paras(slide, x, y, w, h, items, size=14, color=TEXT, spacing=6, bullet="• ", line_spacing=1.15):
    tb = slide.shapes.add_textbox(Inches(x), Inches(y), Inches(w), Inches(h))
    tf = tb.text_frame
    tf.word_wrap = True
    tf.margin_left = tf.margin_right = 0
    tf.margin_top = tf.margin_bottom = 0
    first = True
    for it in items:
        if isinstance(it, tuple):
            text, opts = it
        else:
            text, opts = it, {}
        p = tf.paragraphs[0] if first else tf.add_paragraph()
        first = False
        p.space_after = Pt(spacing)
        p.line_spacing = line_spacing
        if opts.get("indent"):
            p.level = 1
        run = p.add_run()
        run.text = (opts.get("prefix", bullet) if opts.get("prefix") is not None else bullet) + text
        set_font(run, size=opts.get("size", size), bold=opts.get("bold", False),
                 color=opts.get("color", color))
    return tb


def rect(slide, x, y, w, h, fill=WHITE, line=None, rounded=False, shadow=False, lw=1.0):
    from pptx.enum.shapes import MSO_SHAPE
    shp = slide.shapes.add_shape(
        MSO_SHAPE.ROUNDED_RECTANGLE if rounded else MSO_SHAPE.RECTANGLE,
        Inches(x), Inches(y), Inches(w), Inches(h))
    shp.fill.solid()
    shp.fill.fore_color.rgb = rgb(fill)
    if line:
        shp.line.color.rgb = rgb(line)
        shp.line.width = Pt(lw)
    else:
        shp.line.fill.background()
    shp.shadow.inherit = shadow
    if rounded:
        try:
            shp.adjustments[0] = 0.08
        except Exception:
            pass
    return shp


def add_title(slide, title, subtitle=None):
    global PAGE
    PAGE += 1
    slide.background.fill.solid()
    slide.background.fill.fore_color.rgb = rgb(BG)
    rect(slide, 0, 0, SW, 0.12, fill=NAVY)
    rect(slide, 0.55, 0.38, 0.09, 0.62, fill=TEAL)
    add_text(slide, 0.78, 0.30, 11.8, 0.62, title, size=25, bold=True, color=NAVY, anchor=MSO_ANCHOR.MIDDLE)
    if subtitle:
        add_text(slide, 0.78, 0.86, 11.8, 0.3, subtitle, size=11, color=MUTED)
    rect(slide, 0.55, 1.18, SW - 1.1, 0.012, fill=LINE)
    # footer
    add_text(slide, 0.55, 7.16, 8, 0.25, "FaceLivenessApp · 《操作系统》综合实验", size=9, color=MUTED)
    add_text(slide, SW - 1.1, 7.16, 0.55, 0.25, f"{PAGE:02d}", size=9, color=MUTED, align=PP_ALIGN.RIGHT)
    return slide


def add_card(slide, x, y, w, h, title, items, accent=TEAL, title_size=13, body_size=11.5,
             fill=WHITE, line=LINE, bullet="• "):
    rect(slide, x, y, w, h, fill=fill, line=line, rounded=True)
    rect(slide, x, y, 0.07, h, fill=accent)
    add_text(slide, x + 0.22, y + 0.12, w - 0.35, 0.35, title, size=title_size, bold=True, color=NAVY)
    add_paras(slide, x + 0.22, y + 0.55, w - 0.38, h - 0.65, items, size=body_size, spacing=4, bullet=bullet)


def add_placeholder(slide, x, y, w, h, label, howto):
    shp = rect(slide, x, y, w, h, fill="F1F4F8", line="9AA9B8", lw=1.25)
    try:
        shp.line.dash_style = 4  # dash
    except Exception:
        pass
    add_text(slide, x + 0.18, y + 0.16, w - 0.36, 0.35, label, size=13, bold=True, color=NAVY2)
    add_text(slide, x + 0.18, y + 0.55, w - 0.36, h - 0.7, "操作：" + howto, size=10.5, color=MUTED,
             line_spacing=1.12)


def add_table(slide, data, x, y, w, h, col_widths=None, font_size=11, header=True):
    rows, cols = len(data), len(data[0])
    shape = slide.shapes.add_table(rows, cols, Inches(x), Inches(y), Inches(w), Inches(h))
    table = shape.table
    if col_widths:
        for i, cw in enumerate(col_widths):
            table.columns[i].width = Inches(cw)
    for r in range(rows):
        table.rows[r].height = Inches(h / rows)
        for c in range(cols):
            cell = table.cell(r, c)
            cell.text = ""
            p = cell.text_frame.paragraphs[0]
            run = p.add_run()
            run.text = str(data[r][c])
            head = header and r == 0
            set_font(run, size=font_size, bold=head or c == 0, color=WHITE if head else TEXT)
            cell.fill.solid()
            if head:
                cell.fill.fore_color.rgb = rgb(NAVY)
            else:
                cell.fill.fore_color.rgb = rgb("FFFFFF" if r % 2 else "F3F6FA")
            cell.margin_left = Inches(0.08)
            cell.margin_right = Inches(0.06)
            cell.margin_top = Inches(0.03)
            cell.margin_bottom = Inches(0.03)
            cell.vertical_anchor = MSO_ANCHOR.MIDDLE
    return table


def add_picture_box(slide, path, x, y, w, h, caption=None):
    if os.path.exists(path):
        pic = slide.shapes.add_picture(path, Inches(x), Inches(y), width=Inches(w))
        # keep aspect: adjust height if needed
        if pic.height > Inches(h):
            ratio = Inches(h) / pic.height
            pic.height = Inches(h)
            pic.width = int(pic.width * ratio)
            pic.left = Inches(x + (w - pic.width / 914400) / 2)
        if caption:
            add_text(slide, x, y + h + 0.02, w, 0.25, caption, size=9, color=MUTED, align=PP_ALIGN.CENTER)
        return pic
    add_placeholder(slide, x, y, w, h, "【留白：缺图】", f"请将图片放到 {path} 后重新生成。")
    return None


def notes(slide, text):
    slide.notes_slide.notes_text_frame.text = text


# ============================================================ 01 封面
s = prs.slides.add_slide(BLANK)
s.background.fill.solid()
s.background.fill.fore_color.rgb = rgb(NAVY)
rect(s, 0, 0, 0.18, SH, fill=TEAL)
rect(s, 9.9, 0, 0.10, SH, fill="2A4C68")
add_text(s, 1.0, 1.55, 11.3, 1.5, "基于 Android 平台的轻量化 AI 模型部署与优化",
         size=33, bold=True, color=WHITE)
add_text(s, 1.0, 2.55, 11.3, 0.55, "前置摄像头人脸检测、识别与活体检测",
         size=20, color="8FD9D0")
pill = rect(s, 1.0, 3.55, 10.9, 0.62, fill="1B3A54", rounded=True)
add_text(s, 1.25, 3.62, 10.5, 0.48,
         "三模型端侧推理 · 双进程 Binder/AIDL · Semaphore 背压 · 端到端 P50 109 ms",
         size=14, color=WHITE, anchor=MSO_ANCHOR.MIDDLE)
add_text(s, 1.0, 5.35, 9.0, 0.35, "汇报人：____________　　学号：____________　　指导教师：____________",
         size=13, color="C9D6E2")
add_text(s, 1.0, 5.85, 5.0, 0.35, "2026 年 12 月", size=12, color="8A9DB0")
notes(s, "封面信息（姓名/学号/指导教师）请填写。开场一句话：本项目在 Android 真机上离线完成人脸检测、"
         "活体检测与识别，并实现了双进程 Binder/AIDL、线程池、Semaphore 背压等操作系统机制；"
         "最终端到端 P50 为 109 ms。")

# ============================================================ 02 背景与目标
s = add_title(prs.slides.add_slide(BLANK), "选题背景与目标",
              "AI 从算法走向设备：算力、内存、延迟、功耗的四重约束")
add_card(s, 0.7, 1.45, 5.4, 1.25, "算力有限", ["手机 CPU 无独立 GPU，三模型必须在百毫秒级完成"], accent=TEAL, body_size=11)
add_card(s, 0.7, 2.85, 5.4, 1.25, "内存与功耗", ["模型权重、帧缓冲、特征向量同时常驻，需要共享内存与背压策略"], accent=ORANGE, body_size=11)
add_card(s, 0.7, 4.25, 5.4, 1.25, "实时性", ["无界排队会让画面滞后数秒，必须有界控制并主动丢帧"], accent="3F6FA0", body_size=11)
add_card(s, 6.5, 1.45, 6.1, 4.05, "实验目标", [
    "离线可用的三步人脸分析：检测 → 活体 → 识别",
    "三个真实 DNN 全部部署在设备端（非云端、非传统图像处理）",
    "用真实进程 / 线程 / 同步机制体现操作系统原理",
    "完成模型侧与系统侧优化对照，实验数据可复现",
], accent=NAVY, body_size=12)
rect(s, 0.7, 6.05, 11.9, 0.72, fill=WHITE, line=LINE, rounded=True)
add_text(s, 0.9, 6.16, 11.5, 0.5,
         "验收清单：前摄采集 · SCRFD 检测 · EdgeFace 识别 · MiniFASNet 活体 · 双进程 Binder · 线程池 · Semaphore · Perfetto · 优化对照",
         size=11, color=TEXT, anchor=MSO_ANCHOR.MIDDLE)
notes(s, "强调三个客观约束：算力、内存/功耗、实时性。目标部分逐条对应实验要求。")

# ============================================================ 03 系统架构
s = add_title(prs.slides.add_slide(BLANK), "总体架构：两个进程、四类线程",
              "主进程负责采集/UI/匹配，:ai 进程负责三模型推理")
# main process
rect(s, 0.7, 1.45, 5.25, 4.55, fill=WHITE, line=TEAL, rounded=True)
rect(s, 0.7, 1.45, 5.25, 0.52, fill=TEAL, rounded=False)
add_text(s, 0.9, 1.52, 4.9, 0.38, "主进程  com.example.faceapp", size=13, bold=True, color=WHITE)
roles = [
    ("main 线程", "只更新 UI（setImageBitmap）"),
    ("camera-analysis", "CameraX 回调 → Bitmap（t0）"),
    ("SemaphoreGate + infer-1..N", "引擎调用 / 有界并发"),
    ("ipc-call", "Binder 调用 + 2s 超时 + 重连"),
]
for i, (t, d) in enumerate(roles):
    yy = 2.15 + i * 0.92
    rect(s, 0.9, yy, 4.85, 0.78, fill=GRAY_L, line=LINE, rounded=True)
    add_text(s, 1.08, yy + 0.06, 4.5, 0.3, t, size=11.5, bold=True, color=NAVY)
    add_text(s, 1.08, yy + 0.38, 4.5, 0.28, d, size=10, color=MUTED)
# ai process
rect(s, 7.35, 1.45, 5.25, 4.55, fill=WHITE, line=ORANGE, rounded=True)
rect(s, 7.35, 1.45, 5.25, 0.52, fill=ORANGE, rounded=False)
add_text(s, 7.55, 1.52, 4.9, 0.38, "推理进程  :ai", size=13, bold=True, color=WHITE)
add_text(s, 7.55, 2.12, 4.8, 0.32, "FaceEngineService（持有三模型与活体平滑状态）", size=10.5, color=TEXT)
models = [("ScrfdDetector", "det_500m.onnx"), ("MiniFASNetDetector", "minifasnet_v2.onnx"),
          ("EdgeFaceRecognizer", "edgeface_xxs.onnx"), ("LivenessSmoother", "最近 5 帧概率平均")]
for i, (t, d) in enumerate(models):
    yy = 2.55 + i * 0.78
    rect(s, 7.55, yy, 4.85, 0.66, fill=GRAY_L, line=LINE, rounded=True)
    add_text(s, 7.72, yy + 0.04, 4.5, 0.28, t, size=11, bold=True, color=NAVY)
    add_text(s, 7.72, yy + 0.31, 4.5, 0.25, d, size=9.5, color=MUTED)
# arrows
from pptx.enum.shapes import MSO_SHAPE
ar1 = s.shapes.add_shape(MSO_SHAPE.RIGHT_ARROW, Inches(6.05), Inches(2.65), Inches(1.2), Inches(0.34))
ar1.fill.solid(); ar1.fill.fore_color.rgb = rgb(TEAL); ar1.line.fill.background()
add_text(s, 5.95, 2.28, 1.4, 0.3, "AIDL infer", size=9, color=MUTED, align=PP_ALIGN.CENTER)
ar2 = s.shapes.add_shape(MSO_SHAPE.LEFT_ARROW, Inches(6.05), Inches(3.25), Inches(1.2), Inches(0.34))
ar2.fill.solid(); ar2.fill.fore_color.rgb = rgb(ORANGE); ar2.line.fill.background()
add_text(s, 5.95, 3.62, 1.4, 0.3, "EngineReply", size=9, color=MUTED, align=PP_ALIGN.CENTER)
add_text(s, 5.95, 4.05, 1.4, 0.3, "SharedMemory", size=9, color=MUTED, align=PP_ALIGN.CENTER)
add_text(s, 0.7, 6.18, 11.9, 0.5,
         "关键类：FacePipeline · FaceEngine 接口（LocalEngine / RemoteEngine）· FaceEngineService · SemaphoreGate · SystemStats / FrameStats",
         size=10.5, color=MUTED)
notes(s, "重点讲清两个进程与四类线程的分工；在答辩时能指出每类线程的创建位置与职责。")

# ============================================================ 04 三模型与数据流
s = add_title(prs.slides.add_slide(BLANK), "三模型与数据流",
              "检测 → 最大人脸 → 活体 →（通过才）识别")
add_table(s, [
    ["模型", "输入", "输出", "作用"],
    ["SCRFD-500M-KPS", "640 / 320 RGB", "框 + 5 关键点", "人脸检测"],
    ["EdgeFace-XXS", "112×112 RGB", "512 维特征", "身份识别"],
    ["MiniFASNetV2", "80×80 BGR", "3 类概率", "活体（真人 / 打印 / 屏幕）"],
], 0.7, 1.38, 11.95, 2.0, col_widths=[2.9, 2.4, 2.5, 4.15], font_size=11.5)
# flow row 1
boxes1 = ["采集帧", "SCRFD 检测", "取最大人脸", "活体裁剪 2.7×", "MiniFASNet"]
for i, t in enumerate(boxes1):
    x = 0.75 + i * 2.42
    rect(s, x, 3.95, 2.05, 0.78, fill=WHITE, line=TEAL, rounded=True)
    add_text(s, x + 0.08, 4.05, 1.9, 0.58, t, size=11, color=NAVY, align=PP_ALIGN.CENTER, anchor=MSO_ANCHOR.MIDDLE)
    if i < 4:
        a = s.shapes.add_shape(MSO_SHAPE.RIGHT_ARROW, Inches(x + 2.10), Inches(4.19), Inches(0.28), Inches(0.28))
        a.fill.solid(); a.fill.fore_color.rgb = rgb(TEAL); a.line.fill.background()
boxes2 = ["活体通过", "5 点对齐", "EdgeFace 特征", "余弦匹配", "识别结果"]
for i, t in enumerate(boxes2):
    x = 0.75 + i * 2.42
    rect(s, x, 5.05, 2.05, 0.78, fill=WHITE, line=ORANGE, rounded=True)
    add_text(s, x + 0.08, 5.15, 1.9, 0.58, t, size=11, color=NAVY, align=PP_ALIGN.CENTER, anchor=MSO_ANCHOR.MIDDLE)
    if i < 4:
        a = s.shapes.add_shape(MSO_SHAPE.RIGHT_ARROW, Inches(x + 2.10), Inches(5.29), Inches(0.28), Inches(0.28))
        a.fill.solid(); a.fill.fore_color.rgb = rgb(ORANGE); a.line.fill.background()
add_text(s, 0.75, 5.95, 11.8, 0.28, "活体未通过 → 红框 + 跳过识别（不进入匹配环节）", size=10.5, color=RED)
rect(s, 0.7, 6.35, 11.95, 0.62, fill=TEAL_L, rounded=True)
add_text(s, 0.9, 6.44, 11.6, 0.45,
         "先活体后识别的依据：① 省算力（识别 6–27ms）；② 避免攻击样本探测模板库；③ 活体开销小（约 15ms），可前置拦截",
         size=10.5, color=NAVY, anchor=MSO_ANCHOR.MIDDLE)
notes(s, "三模型数据流：检测→最大脸→活体裁剪 2.7×→活体→通过后 5 点对齐→EdgeFace→余弦匹配。"
         "先活体后识别的三条理由要讲出来。")

# ============================================================ 05 模型转换与部署
s = add_title(prs.slides.add_slide(BLANK), "模型转换与端侧部署",
              "从官方权重到 ONNX：数值一致性是接入成功与否的唯一标准")
add_table(s, [
    ["模型", "体积", "一致性验证"],
    ["det_500m.onnx", "2.4 MB", "官方 ONNX；golden 样图检出 6 人脸"],
    ["edgeface_xxs.onnx", "4.9 MB", "PyTorch ↔ ONNX 余弦相似度 1.0"],
    ["minifasnet_v2.onnx", "1.7 MB", "最大绝对误差 1.7e-6"],
], 0.7, 1.42, 6.6, 2.15, col_widths=[2.3, 1.3, 3.0], font_size=11)
add_card(s, 0.7, 3.78, 6.6, 2.95, "端侧部署要点", [
    "assets 没有真实文件路径 → 用 byte[] 构造 OrtSession",
    "Result.get(String) 返回 Optional → 按输出顺序迭代，避免 ClassCastException",
    "输入契约必须与脚本一致：RGB / BGR、归一化范围、输入尺寸",
    "det_500m.onnx 输出维度按 640 静态导出，喂 320 时 ORT 会打 shape 警告（结果正确）",
], accent=TEAL, body_size=10.5)
add_picture_box(s, os.path.join(DOCS, "截图-最优配置.png"), 7.6, 1.45, 4.95, 2.95,
                "真机运行：双进程 + 共享内存 + det320（P50 139 ms / FPS 8.6）")
rect(s, 7.6, 4.85, 4.95, 1.85, fill=WHITE, line=LINE, rounded=True)
add_text(s, 7.8, 4.96, 4.6, 0.32, "为什么先跑通 Python 再上手机？", size=12.5, bold=True, color=NAVY)
add_paras(s, 7.8, 5.32, 4.55, 1.25, [
    "手机端调试慢、不可观测；PC 端可生成 golden 数据逐位比对",
    "同一张图、同一输入，先确认数值一致，再谈性能",
], size=10.5, spacing=3)
notes(s, "转换脚本 tools/export_edgeface.py 与 export_minifas.py。两个数值一致性：EdgeFace 余弦 1.0，"
         "MiniFASNet 最大误差 1.7e-6。部署坑：assets 路径、Result.get 返回 Optional、静态输出维度。")

# ============================================================ 06 数值契约
s = add_title(prs.slides.add_slide(BLANK), "检测与对齐的“数值契约”",
              "照着官方实现逐行翻译，并用基准工具验证数学")
add_card(s, 0.7, 1.42, 5.8, 2.55, "SCRFD 解码（对齐 insightface scrfd.py）", [
    "letterbox 到 640/320；RGB，(x−127.5)/128",
    "3 stride（8/16/32）× 2 anchors：distance2bbox / distance2kps",
    "NMS IoU 0.4、阈值 0.5；坐标按 detScale 反变换回原图",
], accent=TEAL, body_size=10.5)
add_card(s, 6.75, 1.42, 5.85, 2.55, "5 点相似变换对齐（ArcFace 112 模板）", [
    "最小二乘解 4 参数（统一缩放 + 旋转 + 平移）",
    "与 scikit-image 基准最大误差 7.5e-9",
    "双线性 warp；EdgeFace 输入 112×112 RGB (x/127.5−1)",
], accent=ORANGE, body_size=10.5)
add_table(s, [
    ["官方样例", "期望", "BGR 实测", "RGB 实测"],
    ["image_T1.jpg（真人）", "真人", "真人 1.000 ✓", "真人 0.996 ✓"],
    ["image_F1.jpg（打印攻击）", "假脸", "屏幕攻击 0.930 ✓", "真人 0.650 ✗"],
], 0.7, 4.18, 11.9, 1.75, col_widths=[3.4, 1.4, 3.2, 3.9], font_size=11)
rect(s, 0.7, 6.12, 11.9, 0.72, fill=ORANGE_L, rounded=True)
add_text(s, 0.9, 6.22, 11.5, 0.5,
         "结论：MiniFASNet 必须用 BGR；通道顺序搞错会把打印攻击误判为真人（安全失效）",
         size=11.5, bold=True, color=NAVY, anchor=MSO_ANCHOR.MIDDLE)
notes(s, "两个数值契约：SCRFD 解码与 5 点相似变换，误差 7.5e-9。BGR/RGB 对比是最有价值的发现之一："
         "RGB 会把打印攻击放行 0.650。")

# ============================================================ 07 双进程与 AIDL
s = add_title(prs.slides.add_slide(BLANK), "双进程架构与 AIDL",
              "只传必要的小对象，绝不把整帧 Bitmap 塞进 Binder")
rect(s, 0.7, 1.42, 6.4, 2.65, fill="142433", rounded=True)
add_text(s, 0.9, 1.55, 5.9, 0.3, "AndroidManifest.xml", size=10.5, bold=True, color="8FD9D0")
add_text(s, 0.9, 1.88, 5.95, 0.65,
         '<service android:name=".service.FaceEngineService"\n'
         '         android:process=":ai" android:exported="false"/>',
         size=10.5, color="E6EEF5", name="Consolas")
add_text(s, 0.9, 2.62, 5.9, 0.3, "IFaceEngine.aidl", size=10.5, bold=True, color="8FD9D0")
add_text(s, 0.9, 2.92, 5.95, 1.05,
         "interface IFaceEngine {\n"
         "  EngineReply infer(in FrameParcel frame);\n"
         "  int getServicePid();  boolean isReady();  void crashForTest();\n"
         "}",
         size=10.5, color="E6EEF5", name="Consolas")
add_card(s, 7.35, 1.42, 5.3, 2.65, "传输方式演进", [
    "Bitmap 整帧 640×480×4 ≈ 1.15 MB > Binder 1 MB 上限 → TransactionTooLargeException",
    "JPEG q80 ≈ 40–60 KB（基线）：编码约 14 ms + 解码",
    "SharedMemory：整帧 ARGB 零拷贝，编码 9.2 ms、传输 1.3 ms",
], accent=ORANGE, body_size=10.5)
rect(s, 0.7, 4.3, 11.95, 1.55, fill=WHITE, line=LINE, rounded=True)
add_text(s, 0.9, 4.42, 11.5, 0.3, "跨进程数据结构（@Parcelize，Binder/AIDL 传输）", size=12.5, bold=True, color=NAVY)
add_paras(s, 0.9, 4.82, 11.5, 0.95, [
    "FrameParcel：jpeg 或 shm + width / height + requestId + sendTimeMs",
    "EngineReply：code + message + requestId + recvTimeMs + doneTimeMs + servicePid + faces（框/关键点/活体概率/512 维特征）+ 分阶段耗时",
], size=10.5, spacing=3)
rect(s, 0.7, 6.0, 11.95, 0.62, fill=TEAL_L, rounded=True)
add_text(s, 0.9, 6.08, 11.6, 0.45,
         "IPC 日志字段：requestId · sendTime · recvTime · doneTime · servicePid · code（异常状态）",
         size=10.5, color=NAVY, anchor=MSO_ANCHOR.MIDDLE)
notes(s, "AIDL 接口与服务实现位置、数据对象、为什么不能传 Bitmap、JPEG 到共享内存的演进。")

# ============================================================ 08 单进程 vs 双进程
s = add_title(prs.slides.add_slide(BLANK), "单进程 vs 双进程：优化后几乎“免费”",
              "同一接口两种实现：LocalEngine / RemoteEngine")
# big numbers
rect(s, 0.7, 1.45, 5.8, 1.35, fill=WHITE, line=LINE, rounded=True)
add_text(s, 0.95, 1.55, 2.2, 0.35, "单进程", size=12, color=MUTED)
add_text(s, 0.95, 1.9, 3.0, 0.75, "117 ms", size=34, bold=True, color=NAVY)
add_text(s, 3.9, 2.15, 2.4, 0.4, "P50 端到端（det320）", size=10, color=MUTED)
rect(s, 6.85, 1.45, 5.8, 1.35, fill=WHITE, line=TEAL, rounded=True)
add_text(s, 7.1, 1.55, 2.2, 0.35, "双进程（共享内存）", size=12, color=MUTED)
add_text(s, 7.1, 1.9, 3.0, 0.75, "109 ms", size=34, bold=True, color=TEAL)
add_text(s, 10.05, 2.15, 2.4, 0.4, "P50 端到端（det320）", size=10, color=MUTED)
add_table(s, [
    ["指标", "单进程", "双进程（共享内存）"],
    ["总延迟 P50 / P95", "117 / 137 ms", "109 / 136 ms"],
    ["推理 P50 / P95", "71 / 83 ms", "73 / 90 ms"],
    ["IPC 拆分", "—", "传输 1.3 ms + 服务 99 ms（det640）"],
    ["内存 PSS", "225 MB", "主进程 + :ai 分摊（det640 实测 195.7 + 109.8 MB）"],
    ["故障隔离", "无（模型崩溃拖垮 UI）", "有：1.5 s 自动重连"],
], 0.7, 3.1, 11.95, 2.9, col_widths=[2.4, 3.4, 6.15], font_size=10.5)
rect(s, 0.7, 6.25, 11.95, 0.62, fill=TEAL_L, rounded=True)
add_text(s, 0.9, 6.33, 11.6, 0.45,
         "结论：优化后双进程的端到端开销几乎被抵消，换来故障隔离与服务进程更“干净”的推理环境",
         size=11, color=NAVY, anchor=MSO_ANCHOR.MIDDLE)
notes(s, "为什么优化后双进程反而略快：服务进程没有相机/UI 干扰，推理本身更快，抵消传输开销。")

# ============================================================ 09 线程模型
s = add_title(prs.slides.add_slide(BLANK), "线程模型与调度",
              "四类线程职责分离；线程池对比证明“并发不等于加速”")
threads = [
    ("main", "只更新 UI：setImageBitmap / 文字；绝不执行推理"),
    ("camera-analysis", "CameraX 回调：ImageProxy → Bitmap（t0）"),
    ("infer-1 .. infer-N", "Executors.newFixedThreadPool(poolSize)：engine.infer()"),
    ("ipc-call", "RemoteEngine 的 Binder 调用：Future.get(2 s) 超时"),
]
for i, (t, d) in enumerate(threads):
    yy = 1.42 + i * 1.0
    rect(s, 0.7, yy, 5.6, 0.85, fill=WHITE, line=LINE, rounded=True)
    rect(s, 0.7, yy, 0.07, 0.85, fill=TEAL if i != 2 else ORANGE)
    add_text(s, 0.92, yy + 0.08, 5.2, 0.3, t, size=12, bold=True, color=NAVY, name="Consolas" if i else FONT)
    add_text(s, 0.92, yy + 0.42, 5.2, 0.35, d, size=10, color=MUTED)
chart_data = CategoryChartData()
chart_data.categories = ["pool=1", "pool=2", "pool=4"]
chart_data.add_series("P50", (73, 126, 294))
chart_data.add_series("P95", (90, 152, 343))
gf = s.shapes.add_chart(XL_CHART_TYPE.COLUMN_CLUSTERED, Inches(6.6), Inches(1.42), Inches(6.1), Inches(3.35), chart_data)
ch = gf.chart
ch.has_legend = True
ch.legend.position = XL_LEGEND_POSITION.BOTTOM
ch.legend.include_in_layout = False
ch.font.size = Pt(10)
ch.font.name = FONT
plot = ch.plots[0]
plot.gap_width = 90
plot.series[0].format.fill.solid(); plot.series[0].format.fill.fore_color.rgb = rgb(NAVY)
plot.series[1].format.fill.solid(); plot.series[1].format.fill.fore_color.rgb = rgb(TEAL)
for si, series in enumerate(plot.series):
    series.data_labels.show_value = True
    series.data_labels.font.size = Pt(9)
    series.data_labels.number_format = "0"
    series.data_labels.number_format_is_linked = False
add_text(s, 6.6, 4.75, 6.1, 0.3, "推理延迟（ms）随线程池变化（det320 · 共享内存 · 有界）",
         size=10, color=MUTED, align=PP_ALIGN.CENTER)
rect(s, 0.7, 5.75, 11.95, 0.9, fill=ORANGE_L, rounded=True)
add_text(s, 0.9, 5.85, 11.5, 0.7,
         "并发是负优化：单帧推理已吃满 CPU（ORT 内部还有算子级并行），多线程只增加核间争抢与缓存抖动。\n"
         "实测：pool 1→2 延迟 +53%，pool 1→4 延迟涨约 4 倍。",
         size=11, color=NAVY, line_spacing=1.25)
notes(s, "四类线程的创建位置、职责。线程池 1/2/4 对照数据：73/126/294ms。答辩可补充：主线程不做推理的证据可从 Perfetto 看。")

# ============================================================ 10 Semaphore
s = add_title(prs.slides.add_slide(BLANK), "信号量与生产者—消费者",
              "有界在途：拿不到许可就丢帧，绝不排队堆积")
# flow
rect(s, 0.7, 1.42, 2.6, 0.95, fill=WHITE, line=TEAL, rounded=True)
add_text(s, 0.82, 1.52, 2.4, 0.35, "camera-analysis", size=11.5, bold=True, color=NAVY)
add_text(s, 0.82, 1.9, 2.4, 0.3, "生产者：帧 → tryAcquire", size=9.5, color=MUTED)
a = s.shapes.add_shape(MSO_SHAPE.RIGHT_ARROW, Inches(3.4), Inches(1.72), Inches(0.55), Inches(0.35))
a.fill.solid(); a.fill.fore_color.rgb = rgb(TEAL); a.line.fill.background()
rect(s, 4.05, 1.42, 2.7, 0.95, fill=TEAL_L, line=TEAL, rounded=True)
add_text(s, 4.18, 1.52, 2.5, 0.35, "Semaphore(poolSize)", size=11.5, bold=True, color=NAVY)
add_text(s, 4.18, 1.9, 2.5, 0.3, "许可=并发额度；失败即丢帧", size=9.5, color=MUTED)
a = s.shapes.add_shape(MSO_SHAPE.RIGHT_ARROW, Inches(6.85), Inches(1.72), Inches(0.55), Inches(0.35))
a.fill.solid(); a.fill.fore_color.rgb = rgb(ORANGE); a.line.fill.background()
rect(s, 7.5, 1.42, 2.6, 0.95, fill=WHITE, line=ORANGE, rounded=True)
add_text(s, 7.62, 1.52, 2.4, 0.35, "infer-1..N", size=11.5, bold=True, color=NAVY)
add_text(s, 7.62, 1.9, 2.4, 0.3, "消费者：engine.infer()", size=9.5, color=MUTED)
rect(s, 10.35, 1.42, 2.3, 0.95, fill="FBEAEA", line=RED, rounded=True)
add_text(s, 10.48, 1.52, 2.1, 0.35, "丢弃帧", size=11.5, bold=True, color=RED)
add_text(s, 10.48, 1.9, 2.1, 0.3, "recordDrop()", size=9.5, color=MUTED)
# state chips
chips = ["可用许可", "在途任务", "已处理帧", "丢弃帧", "主动跳帧"]
for i, c in enumerate(chips):
    x = 0.7 + i * 2.42
    rect(s, x, 2.72, 2.2, 0.55, fill=WHITE, line=LINE, rounded=True)
    add_text(s, x + 0.07, 2.79, 2.1, 0.4, c, size=10.5, color=NAVY, align=PP_ALIGN.CENTER, anchor=MSO_ANCHOR.MIDDLE)
# code card
rect(s, 0.7, 3.55, 5.9, 2.1, fill="142433", rounded=True)
add_text(s, 0.9, 3.68, 5.5, 0.3, "关键代码（MainActivity.analyzeFrame / 推理任务）", size=10.5, bold=True, color="8FD9D0")
add_text(s, 0.9, 4.02, 5.5, 1.5,
         "if (!gate.tryAcquire()) { gate.recordDrop(); return }\n"
         "exec.execute {\n"
         "  try { out = engine.infer(bitmap, reqId); handle(out) }\n"
         "  finally { gate.release() }   // 异常/超时也释放\n"
         "}",
         size=10, color="E6EEF5", name="Consolas")
# compare
rect(s, 6.85, 3.55, 5.8, 1.55, fill=WHITE, line=TEAL, rounded=True)
add_text(s, 7.05, 3.65, 5.4, 0.3, "有界（pool=1）", size=11, color=MUTED)
add_text(s, 7.05, 3.95, 5.3, 0.65, "P50 109 ms · P95 136 ms", size=19, bold=True, color=TEAL)
rect(s, 6.85, 5.15, 5.8, 1.4, fill="FBEAEA", line=RED, rounded=True)
add_text(s, 7.05, 5.25, 5.4, 0.3, "无限流（pool=4）", size=11, color=MUTED)
add_text(s, 7.05, 5.53, 5.3, 0.65, "P50 1823 ms · P95 4737 ms", size=19, bold=True, color=RED)
add_text(s, 11.2, 5.43, 1.3, 0.5, "16×", size=26, bold=True, color=RED)
add_text(s, 0.7, 6.66, 11.9, 0.4,
         "注意：Semaphore 是进程内线程级信号量，不是跨进程共享；跨进程并发由 Binder 同步调用串行化。",
         size=10.5, color=NAVY)
notes(s, "Semaphore 在哪里 acquire / release（analyzeFrame 与 finally），五类状态，背压的价值（16 倍差距）。"
         "强调它不是跨进程信号量。")

# ============================================================ 11 I/O 事件链
s = add_title(prs.slides.add_slide(BLANK), "摄像头 I/O 事件链：从硬件到 UI",
              "应用不能写硬件中断服务程序，只能观测可观测段")
layers = [
    ("① 摄像头硬件 / 驱动（CMOS → ISP → CSI）", "应用不可见：IRQ / DMA", "D9E2EC", MUTED),
    ("② Camera HAL / cameraserver", "应用不可见：Binder 上游", "D9E2EC", MUTED),
    ("③ CameraX ImageAnalysis", "应用可见：回调到达", TEAL_L, NAVY),
    ("④ camera-analysis：ImageProxy → Bitmap", "【t0 帧到达】", TEAL_L, NAVY),
    ("⑤ Semaphore.tryAcquire → 线程池投递", "【t1 投递】", TEAL_L, NAVY),
    ("⑥ infer-N：engine.infer()", "【t2 开始 → t3 结束】", ORANGE_L, NAVY),
    ("⑦ main：setImageBitmap", "【t4 显示完成】", ORANGE_L, NAVY),
]
for i, (t, d, fill, col) in enumerate(layers):
    yy = 1.38 + i * 0.74
    rect(s, 0.7, yy, 8.6, 0.62, fill=fill, line=LINE, rounded=True)
    add_text(s, 0.88, yy + 0.06, 5.6, 0.5, t, size=10.8, bold=True, color=col, anchor=MSO_ANCHOR.MIDDLE)
    add_text(s, 6.3, yy + 0.06, 2.85, 0.5, d, size=9.6, color=col, align=PP_ALIGN.RIGHT, anchor=MSO_ANCHOR.MIDDLE)
rect(s, 9.5, 1.38, 3.15, 5.62, fill=WHITE, line=ORANGE, rounded=True)
add_text(s, 9.7, 1.52, 2.8, 0.35, "可观测边界（答辩要点）", size=12, bold=True, color=NAVY)
add_paras(s, 9.7, 1.95, 2.78, 4.9, [
    "① ② 属原理层：普通 App 无法读取底层 IRQ/DMA 轨迹",
    "③–⑦ 为可观测层：用 elapsedRealtime 打点测 5 段耗时",
    "同时用 Perfetto 观察线程唤醒、运行、等待状态",
    "不伪造中断函数；不把 CameraX 回调说成硬件中断",
], size=10, spacing=7)
notes(s, "分层事件链与五段埋点；强调应用层看中断的边界，这是老师会问的点。")

# ============================================================ 12 Perfetto
s = add_title(prs.slides.add_slide(BLANK), "Perfetto 证据",
              "抓 10 s 系统 Trace，与五段埋点互相印证")
rect(s, 0.7, 1.42, 5.75, 3.35, fill="142433", rounded=True)
add_text(s, 0.9, 1.55, 5.3, 0.3, "抓取与查看", size=10.5, bold=True, color="8FD9D0")
add_text(s, 0.9, 1.9, 5.4, 2.7,
         "adb shell perfetto -o /data/misc/perfetto-traces/\\\n"
         "  trace.perfetto-trace -t 10s -a com.example.faceapp \\\n"
         "  sched freq idle am wm gfx view binder_driver \\\n"
         "  dalvik camera input res memory\n"
         "adb pull /data/misc/perfetto-traces/trace.perfetto-trace\n"
         "→ 打开 ui.perfetto.dev 拖入",
         size=9.5, color="E6EEF5", name="Consolas", line_spacing=1.2)
add_card(s, 0.7, 4.95, 5.75, 1.75, "本次抓取", [
    "trace 大小 33.5 MB；已确认包含 cam.convert / infer.run / ui.render / frame 四个应用标签",
    "分别验证：推理只在 infer-1 线程、主线程只做 UI、双进程 binder_driver 事务",
], accent=TEAL, body_size=10)
add_placeholder(s, 6.75, 1.42, 5.85, 2.55, "【留白：Perfetto 线程调度截图】",
                "打开 trace → 展开 com.example.faceapp 进程 → 找到 infer-1 的 Running 片段与 main 线程 → 截图粘贴到此处。"
                "说明：主线程只做 UI，推理不在主线程。")
add_placeholder(s, 6.75, 4.15, 5.85, 2.55, "【留白：Binder / 线程状态截图】",
                "展开 binder_driver 轨道与 infer-1 的 Running / Runnable / Sleeping 状态 → 截取双进程事务与等待片段 → 粘贴到此处。")
notes(s, "Perfetto 截图需现场补：trace 在 artifacts/trace.perfetto-trace（33.5MB，未入库）。"
         "操作说明已写在留白框。")

# ============================================================ 13 优化总览
s = add_title(prs.slides.add_slide(BLANK), "优化对照总览：-38% 延迟，+74% FPS",
              "系统侧减少数据搬运 + 模型侧降低输入分辨率")
chart_data = CategoryChartData()
chart_data.categories = ["基线 JPEG+640", "共享内存+640", "共享内存+320"]
chart_data.add_series("P50", (175, 152, 109))
chart_data.add_series("P95", (214, 190, 136))
gf = s.shapes.add_chart(XL_CHART_TYPE.COLUMN_CLUSTERED, Inches(0.7), Inches(1.42), Inches(7.0), Inches(4.05), chart_data)
ch = gf.chart
ch.has_legend = True
ch.legend.position = XL_LEGEND_POSITION.BOTTOM
ch.legend.include_in_layout = False
ch.font.size = Pt(10)
ch.font.name = FONT
plot = ch.plots[0]
plot.gap_width = 90
plot.series[0].format.fill.solid(); plot.series[0].format.fill.fore_color.rgb = rgb(NAVY)
plot.series[1].format.fill.solid(); plot.series[1].format.fill.fore_color.rgb = rgb(TEAL)
for series in plot.series:
    series.data_labels.show_value = True
    series.data_labels.font.size = Pt(9)
    series.data_labels.number_format = "0"
    series.data_labels.number_format_is_linked = False
add_text(s, 0.7, 5.55, 7.0, 0.3, "端到端延迟（ms），双进程 · pool1 · 有界", size=10, color=MUTED, align=PP_ALIGN.CENTER)
# stat cards
rect(s, 8.0, 1.42, 4.65, 1.25, fill=WHITE, line=TEAL, rounded=True)
add_text(s, 8.2, 1.52, 4.3, 0.3, "总延迟 P50", size=11, color=MUTED)
add_text(s, 8.2, 1.85, 2.2, 0.65, "109 ms", size=25, bold=True, color=TEAL)
add_text(s, 10.45, 2.0, 2.0, 0.4, "175 → 109", size=12, color=MUTED)
rect(s, 8.0, 2.85, 4.65, 1.25, fill=WHITE, line=ORANGE, rounded=True)
add_text(s, 8.2, 2.95, 4.3, 0.3, "有效 FPS", size=11, color=MUTED)
add_text(s, 8.2, 3.28, 2.2, 0.65, "10.8", size=25, bold=True, color=ORANGE)
add_text(s, 10.45, 3.43, 2.0, 0.4, "6.2 → 10.8", size=12, color=MUTED)
rect(s, 8.0, 4.28, 4.65, 1.75, fill=WHITE, line=LINE, rounded=True)
add_text(s, 8.2, 4.38, 4.3, 0.3, "IPC 三段（det640）", size=11, color=MUTED)
add_paras(s, 8.2, 4.72, 4.3, 1.25, [
    "JPEG 编码：14.0 → 9.2 ms",
    "Binder 传输：1.9 → 1.3 ms",
    "服务（解码+推理）：112.2 → 99.1 ms",
], size=10.5, spacing=2, bullet="• ")
rect(s, 0.7, 6.2, 11.95, 0.65, fill=TEAL_L, rounded=True)
add_text(s, 0.9, 6.28, 11.6, 0.5,
         "一句话：减少数据搬运 + 降输入分辨率 = 端到端 -38%；并发推理是负优化、跳帧只省资源",
         size=11, color=NAVY, anchor=MSO_ANCHOR.MIDDLE)
notes(s, "优化总览：175→152（共享内存）→109（det320）。数据来自 docs/opt_*.csv。")

# ============================================================ 14 精度代价
s = add_title(prs.slides.add_slide(BLANK), "精度代价：快了多少，丢了多少",
              "降分辨率 / 多帧平均 / 通道顺序，都会改变结果")
add_table(s, [
    ["检测（t1.jpg）", "det640", "det320"],
    ["检出数量", "6", "6（召回 6/6）"],
    ["平均置信度", "0.862", "0.837"],
    ["框 IoU（vs 640）", "—", "0.916"],
    ["image_T1 召回 / IoU", "1/1", "1/1 / 0.969"],
], 0.7, 1.42, 6.1, 2.6, col_widths=[2.4, 1.7, 2.0], font_size=10.5)
add_card(s, 0.7, 4.25, 6.1, 1.65, "识别：多帧平均注册", [
    "单帧注册相似度曾低至 0.34（被拒）",
    "取最近 5 帧特征平均后再 L2 归一化 → 0.93",
], accent=TEAL, body_size=10.5)
add_card(s, 7.0, 1.42, 5.65, 2.6, "活体：通道顺序决定安全", [
    "真人样例 BGR / RGB 均判真人（1.000 / 0.996）",
    "打印攻击样例：BGR 判屏幕攻击 0.930；RGB 误判真人 0.650",
    "结论：必须保持 BGR 预处理",
], accent=ORANGE, body_size=10.5)
rect(s, 7.0, 4.25, 5.65, 1.65, fill=WHITE, line=LINE, rounded=True)
add_text(s, 7.2, 4.38, 5.2, 0.3, "结论", size=12.5, bold=True, color=NAVY)
add_paras(s, 7.2, 4.75, 5.2, 1.05, [
    "前置近距场景可接受；远距离小脸需谨慎",
    "阈值 0.4 为经验值，应以同人 / 异人分布标定",
], size=10.5, spacing=4)
add_text(s, 0.7, 6.1, 11.9, 0.7,
         "另注：det_500m.onnx 输出维度按 640 静态导出，喂 320 时 ORT 打 shape 警告（结果正确）；"
         "更严谨的做法是用动态轴重导。",
         size=10, color=MUTED)
notes(s, "精度代价：检测召回不变但置信度略降、IoU 0.92-0.97；识别多帧平均 0.34→0.93；活体通道顺序必须 BGR。")

# ============================================================ 15 失败案例
s = add_title(prs.slides.add_slide(BLANK), "失败案例与局限",
              "真实调试中遇到的问题，以及我们怎么修的")
add_placeholder(s, 0.7, 1.42, 5.6, 3.55, "【留白：近距大脸误判截图】",
                "把脸贴近镜头至占画面 >60%，等待出现红框 +「活体：攻击」（实测约 0.63），截图粘贴此处。"
                "说明：裁剪按 2.7 倍外扩会越界，输入分布与训练集不符。")
add_card(s, 0.7, 5.15, 5.6, 1.75, "经验：native 崩溃的根因", [
    "切模式时 onDestroy 关闭 ONNX 会话，推理线程仍在 session.run() → SIGSEGV",
    "修复：先 shutdown 线程池 + awaitTermination(3s)，再 close 会话",
], accent=RED, body_size=10)
issues = [
    ("单帧注册抖动", "相似度 0.34 → 多帧平均 0.93"),
    ("模板不持久化", "重启 App 清空（后续接 Room）"),
    ("det320 shape 警告", "静态输出维度；结果正确，宜动态轴重导"),
    ("仅 arm64 / 竖屏锁定", "无横屏布局、模拟器不可用"),
    ("近距大脸误判", "活体裁剪越界（见左图留白）"),
]
for i, (t, d) in enumerate(issues):
    yy = 1.42 + i * 0.84
    rect(s, 6.65, yy, 6.0, 0.72, fill=WHITE, line=LINE, rounded=True)
    add_text(s, 6.85, yy + 0.06, 2.3, 0.3, t, size=11, bold=True, color=NAVY)
    add_text(s, 6.85, yy + 0.38, 5.6, 0.28, d, size=9.8, color=MUTED)
notes(s, "失败案例：近距大脸误判（需补图）、单帧抖动、模板不持久化、静态输出维度、仅 arm64；"
         "以及最严重的一次 native 崩溃与修复方法。")

# ============================================================ 16 工程与协作
s = add_title(prs.slides.add_slide(BLANK), "工程与协作证据",
              "模块化源码 + 语义化提交 + 完整文档体系")
rect(s, 0.7, 1.42, 5.7, 3.3, fill="142433", rounded=True)
add_text(s, 0.9, 1.55, 5.2, 0.3, "源码模块（app/src/main/java/com/example/faceapp/）", size=10, bold=True, color="8FD9D0")
add_text(s, 0.9, 1.9, 5.35, 2.75,
         "core/         Types, FaceMath, ImageOps, NormCrop, TemplateStore\n"
         "detector/     ScrfdDetector\n"
         "liveness/     MiniFASNetDetector\n"
         "recognizer/   EdgeFaceRecognizer\n"
         "pipeline/     FacePipeline\n"
         "engine/       FaceEngine, LocalEngine, RemoteEngine\n"
         "service/      FaceEngineService (:ai)\n"
         "sync/         SemaphoreGate\n"
         "metrics/      SystemStats, FrameStats\n"
         "ui/           DebugDialog      config/ AppConfig",
         size=9.8, color="E6EEF5", name="Consolas")
add_placeholder(s, 6.75, 1.42, 5.9, 2.55, "【留白：Git 提交历史截图】",
                "在仓库根目录执行 git log --oneline --graph --decorate -20 并截图，粘贴此处。"
                "说明：14 次语义化提交（chore / feat / fix / docs）。")
rect(s, 6.75, 4.1, 5.9, 1.55, fill=WHITE, line=LINE, rounded=True)
add_text(s, 6.95, 4.22, 5.5, 0.3, "仓库与文档", size=12, bold=True, color=NAVY)
add_paras(s, 6.95, 4.58, 5.5, 0.95, [
    "96 个跟踪文件，仓库约 52.9 MB；dist/ 含 release APK",
    "文档：路线 / 环境 / 调研 / OS 设计 / 调试记录 / 基线 / 优化 / 验收 / 使用说明 / PPT 大纲",
], size=9.5, spacing=3)
rect(s, 0.7, 5.0, 5.7, 1.9, fill=ORANGE_L, rounded=True)
add_text(s, 0.9, 5.12, 5.35, 0.3, "模型许可声明", size=12, bold=True, color=NAVY)
add_paras(s, 0.9, 5.48, 5.35, 1.3, [
    "SCRFD / EdgeFace：非商用研究许可",
    "MiniFASNet：Apache-2.0",
    "仓库同时提供模型与转换脚本，仅用于课程学习",
], size=10, spacing=3)
notes(s, "Git 提交历史截图需现场补（留白已写操作）。强调模块划分与文档体系。")

# ============================================================ 17 创新点
s = add_title(prs.slides.add_slide(BLANK), "创新点",
              "把“能跑”做成“能讲清、能复现”的系统工程")
inv = [
    ("01", "同一接口两实现", "LocalEngine / RemoteEngine 共用 FaceEngine，调试面板一键切换，配置即对照实验"),
    ("02", "IPC 三段拆分", "编码 / 传输 / 服务分开统计，定位到“序列化才是瓶颈”，而非 Binder 本身"),
    ("03", "多帧平均注册", "5 帧特征平均后重新归一化，同人相似度 0.34 → 0.93"),
    ("04", "共享内存 + 降输入分辨率", "JPEG → SharedMemory 省 23 ms；检测 640→320 省 43 ms，端到端 -38%"),
    ("05", "完整可观测体系", "t0..t4 五段埋点 + CSV + P50/P95 + Perfetto，实验可复现"),
]
positions = [(0.7, 1.45), (4.65, 1.45), (8.6, 1.45), (0.7, 3.75), (4.65, 3.75)]
for (x, y), (n, t, d) in zip(positions, inv):
    rect(s, x, y, 3.7, 2.05, fill=WHITE, line=LINE, rounded=True)
    add_text(s, x + 0.22, y + 0.12, 0.6, 0.45, n, size=18, bold=True, color=TEAL)
    add_text(s, x + 0.22, y + 0.62, 3.25, 0.35, t, size=12, bold=True, color=NAVY)
    add_text(s, x + 0.22, y + 1.02, 3.25, 0.95, d, size=9.8, color=MUTED, line_spacing=1.15)
add_text(s, 8.6, 3.75, 3.7, 0.0, "", size=1)
rect(s, 0.7, 6.18, 11.95, 0.62, fill=NAVY, rounded=True)
add_text(s, 0.9, 6.26, 11.6, 0.45, "核心：把进程、线程、同步机制做进真实 App —— 不是模拟器，而是可演示、可测量、可复现的工程",
         size=11.5, color=WHITE, align=PP_ALIGN.CENTER, anchor=MSO_ANCHOR.MIDDLE)
notes(s, "创新点逐条讲：接口抽象带来可对照；IPC 拆分带来新发现；多帧注册、共享内存、可观测体系。")

# ============================================================ 18 总结与展望
s = add_title(prs.slides.add_slide(BLANK), "总结与展望", "达成全部必做项，并完成模型侧/系统侧优化对照")
add_card(s, 0.7, 1.42, 5.9, 4.55, "已达成", [
    "三模型端侧推理：检测 / 识别 / 活体全部真实部署",
    "双进程 + AIDL/Binder：PID、IPC 日志、超时、自动重连",
    "四类线程 + 线程池 1/2/4 对照（并发负优化）",
    "Semaphore 有界在途 + 丢帧；无限流对照差 16 倍",
    "五段埋点 + CSV + Perfetto，基线数据完整",
    "优化对照：P50 175→109 ms，FPS 6.2→10.8",
    "Release APK v1.0.0 真机验证通过",
], accent=TEAL, body_size=10.5)
add_card(s, 6.75, 1.42, 5.9, 4.55, "展望", [
    "模板持久化：Room / DataStore，重启不丢",
    "模型量化：FP16 / INT8，平衡精度与速度",
    "det_500m 动态轴重导，消除 shape 警告",
    "横屏适配与多机型兼容性测试",
    "1:N 人脸检索与阈值自适应",
    "活体近距误判优化（自适应裁剪）",
], accent=ORANGE, body_size=10.5)
rect(s, 0.7, 6.15, 11.95, 0.7, fill=NAVY, rounded=True)
add_text(s, 0.9, 6.24, 11.6, 0.5, "Q & A　　谢谢！", size=18, bold=True, color=WHITE,
         align=PP_ALIGN.CENTER, anchor=MSO_ANCHOR.MIDDLE)
notes(s, "总结必做项全部达成；展望列出后续可改进点；进入 Q&A。")

# ============================================================ 19 演示动线
s = add_title(prs.slides.add_slide(BLANK), "附录：现场演示动线（8–10 分钟）",
              "演示前：装好 release APK、准备好打印照片与另一台播放视频的设备")
rows = [
    ["时间", "动作", "讲解点"],
    ["0:00–1:00", "打开 App，正脸对镜头", "绿框 + 关键点 + 检测耗时"],
    ["1:00–2:30", "输入姓名 → 注册 → 脸移开再回来", "识别：姓名（0.9x）；5 帧平均"],
    ["2:30–4:00", "打印照片 / 另一屏对着镜头", "红框 + 活体：攻击 + 跳过识别"],
    ["4:00–6:00", "打开调试页", "两个 PID、IPC 次数与时延、许可/在途/丢帧、P50/P95"],
    ["6:00–7:00", "点「杀死推理服务」", "断连提示 → 1.5s 自动重连（PID 变化）"],
    ["7:00–8:00", "切单进程 → 单 PID → 切回", "单/双进程对比"],
    ["8:00–9:00", "线程池 1 → 4", "延迟明显变大（并发负优化）"],
    ["9:00–10:00", "关闭限流", "延迟飙到秒级（背压价值）"],
]
add_table(s, rows, 0.7, 1.42, 11.95, 5.0, col_widths=[1.7, 4.9, 5.35], font_size=10.5)
add_text(s, 0.7, 6.6, 11.9, 0.4,
         "提示：调试面板按钮在对话框下半部分，需向上滑动；演示前先试跑一遍。",
         size=10, color=MUTED)
notes(s, "演示脚本；调试面板要向上滑；演示前先完整走一遍流程。")

prs.save(OUT)
print("saved:", OUT, "slides:", len(prs.slides))
