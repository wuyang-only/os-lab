# -*- coding: utf-8 -*-
"""在本地新版 PPT 中插入两页补充实验数据（精度评测 / CPU-Jank-IPC），不改动其它页面内容。"""
import os

from pptx import Presentation
from pptx.util import Inches, Pt
from pptx.dml.color import RGBColor
from pptx.enum.text import PP_ALIGN, MSO_ANCHOR
from pptx.enum.shapes import MSO_SHAPE
from pptx.oxml.ns import qn

ROOT = r"D:\android_AI_facial_recognition"
DOCS = os.path.join(ROOT, "docs")
PPT = os.path.join(DOCS, "ai人脸识别实验汇报.pptx")
TMP = os.path.join(DOCS, "_ai人脸识别实验汇报.work.pptx")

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
SW, SH = 13.333, 7.5


def rgb(h):
    return RGBColor.from_string(h)


def set_font(run, size=14, bold=False, color=TEXT, name=FONT):
    f = run.font
    f.size = Pt(size)
    f.bold = bold
    f.name = name
    f.color.rgb = rgb(color)
    rPr = run._r.get_or_add_rPr()
    ea = rPr.find(qn("a:ea"))
    if ea is None:
        ea = rPr.makeelement(qn("a:ea"), {})
        rPr.append(ea)
    ea.set("typeface", name)


def add_text(slide, x, y, w, h, text, size=14, bold=False, color=TEXT, align=PP_ALIGN.LEFT,
             anchor=MSO_ANCHOR.TOP, line_spacing=1.1):
    tb = slide.shapes.add_textbox(Inches(x), Inches(y), Inches(w), Inches(h))
    tf = tb.text_frame
    tf.word_wrap = True
    tf.margin_left = tf.margin_right = 0
    tf.margin_top = tf.margin_bottom = 0
    tf.vertical_anchor = anchor
    p = tf.paragraphs[0]
    p.alignment = align
    p.line_spacing = line_spacing
    r = p.add_run(); r.text = text
    set_font(r, size=size, bold=bold, color=color)
    return tb


def add_paras(slide, x, y, w, h, items, size=11, color=TEXT, spacing=3, bullet="• ", line_spacing=1.15):
    tb = slide.shapes.add_textbox(Inches(x), Inches(y), Inches(w), Inches(h))
    tf = tb.text_frame
    tf.word_wrap = True
    tf.margin_left = tf.margin_right = 0
    tf.margin_top = tf.margin_bottom = 0
    for i, it in enumerate(items):
        p = tf.paragraphs[0] if i == 0 else tf.add_paragraph()
        p.space_after = Pt(spacing)
        p.line_spacing = line_spacing
        r = p.add_run()
        r.text = (bullet if bullet is not None else "") + it
        set_font(r, size=size, color=color)
    return tb


def rect(slide, x, y, w, h, fill=WHITE, line=LINE, rounded=True):
    shp = slide.shapes.add_shape(
        MSO_SHAPE.ROUNDED_RECTANGLE if rounded else MSO_SHAPE.RECTANGLE,
        Inches(x), Inches(y), Inches(w), Inches(h))
    shp.fill.solid(); shp.fill.fore_color.rgb = rgb(fill)
    if line:
        shp.line.color.rgb = rgb(line); shp.line.width = Pt(0.75)
    else:
        shp.line.fill.background()
    shp.shadow.inherit = False
    if rounded:
        try:
            shp.adjustments[0] = 0.08
        except Exception:
            pass
    return shp


def add_card(slide, x, y, w, h, title, items, accent=TEAL, body_size=10.5):
    rect(slide, x, y, w, h, fill=WHITE)
    rect(slide, x, y, 0.07, h, fill=accent, line=None, rounded=False)
    add_text(slide, x + 0.22, y + 0.12, w - 0.35, 0.34, title, size=12.5, bold=True, color=NAVY)
    add_paras(slide, x + 0.22, y + 0.53, w - 0.38, h - 0.62, items, size=body_size,
              spacing=2, bullet="• ")


def add_footer(slide, page):
    add_text(slide, 0.55, 7.16, 8.0, 0.25, "FaceLivenessApp · 《操作系统》综合实验", size=9, color=MUTED)
    add_text(slide, 12.23, 7.16, 0.55, 0.25, f"{page:02d}", size=9, color=MUTED, align=PP_ALIGN.RIGHT)


def add_title(slide, title, subtitle):
    slide.background.fill.solid()
    slide.background.fill.fore_color.rgb = rgb(BG)
    rect(slide, 0, 0, SW, 0.12, fill=NAVY, line=None, rounded=False)
    rect(slide, 0.55, 0.38, 0.09, 0.62, fill=TEAL, line=None, rounded=False)
    add_text(slide, 0.78, 0.30, 11.8, 0.62, title, size=25, bold=True, color=NAVY, anchor=MSO_ANCHOR.MIDDLE)
    add_text(slide, 0.78, 0.86, 12.0, 0.30, subtitle, size=11, color=MUTED)
    rect(slide, 0.55, 1.18, SW - 1.1, 0.012, fill=LINE, line=None, rounded=False)


def add_picture(slide, path, x, y, w):
    slide.shapes.add_picture(path, Inches(x), Inches(y), width=Inches(w))


def set_para_exact(shape, old, new):
    """把某段文字替换为 new，保留该段第一个 run 的格式。"""
    if not shape.has_text_frame:
        return False
    changed = False
    for p in shape.text_frame.paragraphs:
        if p.text.strip() != old:
            continue
        if not p.runs:
            p.add_run().text = new
        else:
            p.runs[0].text = new
            for r in p.runs[1:]:
                r._r.getparent().remove(r._r)
        changed = True
    return changed


def main():
    prs = Presentation(PPT)
    blank = prs.slide_layouts[6]

    # ==================================================== 精度评测
    s = prs.slides.add_slide(blank)
    add_title(s, "精度评测与阈值标定（教学数据集）",
              "补充实验｜同一套公开素材 + 固定增广；小样本结论仅适用于教学数据集")
    add_card(s, 0.70, 1.32, 6.55, 1.35, "检测｜20 张图 / 45 张脸", [
        "det640 / det320：Recall 1.000、Precision 1.000；平均置信度 0.848 → 0.812",
    ], accent=TEAL, body_size=10.5)
    add_card(s, 0.70, 2.82, 6.55, 1.35, "识别｜6 个身份 / 168 同人对 / 960 异人对", [
        "同人最低 0.746、异人最高 0.301；阈值 0.40：FAR 0/960、FRR 0/168；EER 阈值 0.31",
    ], accent=NAVY, body_size=10.5)
    add_card(s, 0.70, 4.32, 6.55, 1.35, "活体｜45 个单帧（全部脸）", [
        "35/45 = 77.8%；T1 真人 5/5、攻击 10/10；t1 小脸 20/30（face0/5 被误拒）",
    ], accent=ORANGE, body_size=10.5)
    rect(s, 0.70, 5.85, 6.55, 0.82, fill=TEAL_L, line=None)
    add_text(s, 0.90, 5.95, 6.15, 0.64,
             "阈值 0.40 的依据：零错误平台 0.31–0.746，FAR≤1% 最低阈值 0.28；App 调试页可切换 0.30–0.60；实际运行时取最大脸并做 5 帧平滑。",
             size=9.5, color=NAVY, line_spacing=1.08)
    add_picture(s, os.path.join(DOCS, "eval_recognition_hist.png"), 7.65, 1.35, 4.40)
    add_text(s, 7.65, 3.93, 4.40, 0.22, "识别相似度分布（同人 vs 异人）", size=9, color=MUTED, align=PP_ALIGN.CENTER)
    add_picture(s, os.path.join(DOCS, "eval_liveness_scores.png"), 7.78, 4.28, 4.15)
    add_text(s, 7.78, 6.63, 4.15, 0.22, "活体真人概率（T1 / t1 / F1 / F2）", size=9, color=MUTED, align=PP_ALIGN.CENTER)
    add_footer(s, 19)
    s.notes_slide.notes_text_frame.text = (
        "精度评测基于教学数据集：公开样例 + 固定光度增广。检测45张脸；识别为6个身份的对齐增广，"
        "168同人对/960异人对；活体45个单帧。活体77.8%是对全部脸的更严格单帧评测，主要误拒在t1小脸face0/5；"
        "App实际取最大脸并做5帧平滑。阈值0.40位于0.31-0.746零错误平台内。详见docs/10。")

    # ==================================================== CPU/Jank/IPC
    s = prs.slides.add_slide(blank)
    add_title(s, "线程 CPU / Jank 与 IPC 超时验证",
              "补充实验｜3 次 × 15 s 真机采集；应用 CPU = :ai + main；SIGSTOP 冻结推理服务 5 s")
    add_picture(s, os.path.join(DOCS, "thread_pool_metrics.png"), 0.70, 1.35, 7.00)
    add_text(s, 0.70, 6.22, 7.00, 0.22, "线程池 1/2/4：P50 / CPU / Jank / FPS（3 次 × 15 s）", size=9, color=MUTED, align=PP_ALIGN.CENTER)
    add_card(s, 7.95, 1.35, 4.70, 2.15, "线程池 1 / 2 / 4", [
        "P50 133 → 235 → 452 ms",
        "P95 152 → 276 → 525 ms",
        "FPS 8.75 → 9.39 → 9.19",
        "CPU 59.1 → 69.7 → 69.8 %（8核）",
        "Jank 15.6 → 44.5 → 48.8 %",
    ], accent=TEAL, body_size=10)
    add_text(s, 7.95, 3.60, 4.70, 0.25, "IPC 超时实测（SIGSTOP 5 s）", size=10.5, bold=True, color=NAVY)
    add_picture(s, os.path.join(DOCS, "_ppt_ipc_timeout_crop.png"), 7.95, 3.88, 4.00)
    add_text(s, 7.95, 6.28, 4.70, 0.22, "冻结后连续 code=-3；解冻后恢复 code=0", size=9, color=MUTED)
    rect(s, 0.70, 6.55, 11.95, 0.50, fill=TEAL_L, line=None)
    add_text(s, 0.90, 6.63, 11.6, 0.36,
             "结论：并发并不加速——池 1→4 吞吐仅 +5%，P50 3.4×、Jank 3.1×；IPC 逐请求日志、2 s 超时与缺模型错误提示均已真机验证。",
             size=10.5, color=NAVY, anchor=MSO_ANCHOR.MIDDLE)
    add_footer(s, 20)
    s.notes_slide.notes_text_frame.text = (
        "线程池1/2/4真机3次×15s：P50 133/235/452ms，P95 152/276/525ms，FPS 8.75/9.39/9.19，"
        "应用CPU占8核59.1/69.7/69.8%，Jank 15.6/44.5/48.8%。IPC用SIGSTOP冻结服务5秒，"
        "主界面显示推理失败/IPC超时，code=-3，解冻后恢复；缺模型APK显示模型未就绪。详见docs/11。")

    # ==================================================== 插入到“谢谢”之前，并修正页码
    sld_ids = prs.slides._sldIdLst
    new_ids = list(sld_ids)[-2:]
    for el in new_ids:
        sld_ids.remove(el)
    target = list(sld_ids)[18]  # 当前第19页“谢谢”
    for el in new_ids:
        target.addprevious(el)

    for idx, slide in enumerate(prs.slides, start=1):
        for sh in slide.shapes:
            if sh.has_text_frame:
                t = sh.text_frame.text.strip()
                if t.isdigit() and 7.0 <= sh.top / 914400.0 <= 7.3:
                    if sh.text_frame.paragraphs and sh.text_frame.paragraphs[0].runs:
                        sh.text_frame.paragraphs[0].runs[0].text = f"{idx:02d}"
                        for r in sh.text_frame.paragraphs[0].runs[1:]:
                            r._r.getparent().remove(r._r)

    # 新功能：模板已持久化，更新失败案例/展望中的旧描述
    for sh in prs.slides[14].shapes:
        set_para_exact(sh, "模板不持久化", "模板已持久化")
        set_para_exact(sh, "重启 App 清空（后续接 Room）", "files/templates.json；支持改名 / 更新人脸 / 删除")

    for sh in prs.slides[17].shapes:
        if sh.has_text_frame:
            for p in sh.text_frame.paragraphs:
                if "模板持久化" in p.text and p.runs:
                    p.runs[0].text = "• 模板加密 / 多用户管理：本地加密与权限保护"
                    for r in p.runs[1:]:
                        r._r.getparent().remove(r._r)

    prs.save(TMP)
    os.replace(TMP, PPT)
    print("saved", PPT, "slides", len(prs.slides))


if __name__ == "__main__":
    main()
