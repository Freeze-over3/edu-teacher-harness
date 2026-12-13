"""区分可上传的纸面作答与只需当面完成的任务。题号在发布后始终沿用整份原号。"""
import re

from app.core.errors import BadRequest

_ORAL = re.compile(r"口述|口语|口头|听说|朗诵|朗读|背诵|复述|演唱|展示|演示|演奏|表演|诵读|说一说|现场练习|听读|跟读|口算口答|听辨口答")
_PRACTICE = re.compile(r"实践|观察|实验|操作|探究|活动|创作|劳动")
_ON_SITE = re.compile(r"说出|说说|讲给|讲述|介绍给|当面|当堂|演示|展示|表演|下次课|下节课|比划|做一做|动一动|摆一摆|拍手|跳绳|整理|只需观察|无需提交|不用提交")
_WRITTEN = re.compile(r"书面|写[上下出入在好成清明一两每几句段完整]|[抄默仿书填续]写(?![着。])|填[空入表]|[＿_]{2,}|作业本|画[出上好一两图]|画[大小]?图|绘[制画出]|设计图|标[注出记]|圈[出选]|连线|勾选|记录|制表|列表|表格|答题[纸卡]|交[一份上]|上交|上传|拍照[发交并]|提交照片|粘贴|摘抄|列式|计算过程|选择正确|A[.．、].*B[.．、]|\b(?:write|fill in|draw|record)\b",re.I)
# 仅消去同一否定短语中的并列动作。逗号、转折或新的肯定要求会结束否定范围。
_NEG_ACTION = (
    r"(?:书面(?:作答|记录|答案|材料)?|写(?:下来|稿子?|文字|下|字|作业)?|记录|动笔|"
    r"拍照(?:并?上传|提交)?|上传|提交|上交|录像|录音)"
    r"(?:书面材料|文字|照片|图片|作业|稿件|文件|视频|音频|作品)?"
)
_NEGATIVE = re.compile(
    rf"(?:不必|不用|不需(?:要)?|无需|不要求|不要|免)(?:再|进行)?{_NEG_ACTION}"
    rf"(?:[ \t　]*(?:或者|以及|或|和|及|、|并)[ \t　]*(?:{_NEG_ACTION}|文字|照片|图片|稿件|文件|视频|音频))*"
)


def submission_mode(item):
    explicit = item.get("submission_mode")
    if explicit not in (None,"","offline","upload"):
        raise BadRequest("题目提交方式须为 upload 或 offline。")
    if explicit:
        return explicit
    label = str(item.get("type") or "")
    stem = str(item.get("stem") or "")
    if item.get("custom_type") is True:
        if re.search(r"书面|阅读理解|写作|作文|习作|默写|填空|选择|记录表",label):
            return "upload"
        if _ORAL.search(label):
            return "offline"
    plain = _NEGATIVE.sub("",stem)
    # 朗诵材料中的“画面、写着、画了一幅画”等叙述不构成书面交付。
    if _ORAL.search(label):
        plain = re.sub(r"^(?:【可口答】)?读一读[：:][^\n]+\n(?=\S)", "", plain)
        plain = re.sub(r"用(?:小?纸片|纸卡|棋子|积木|手指)标[注出记]", "", plain)
    if _WRITTEN.search(plain):
        return "upload"
    if _ORAL.search(label) or re.search(r"仅需口头|只需口头|无需书面|只需朗读|只需朗诵|无需提交|不用提交",stem):
        return "offline"
    if _PRACTICE.search(label) and (_ORAL.search(plain) or _ON_SITE.search(plain) or
            label in ("实践任务","劳动实践","口头实践题","动作练习","实验展示","观察任务") and
            not re.search(r"回答|为什么|简述|解释|说明理由|完成下列|有哪些|分析|推断|结论是|求出",plain)):
        return "offline"
    return "upload"


def upload_questions(questions):
    return [q for q in questions if submission_mode(q)=="upload"]


def require_upload(questions):
    active = upload_questions(questions)
    if not active:
        raise BadRequest("本次均为线下任务，无需上传或批改答卷。",code="offline_only")
    return active
