from pathlib import Path
import sys,json,re
import bank
STAGES="预习 新授巩固 单元复习 错题订正 实践拓展".split()
PERIODS="课堂 放学后 周末 假期 无作业日".split()
def require(ok,msg):
    if not ok: raise ValueError(msg)
def validate(d):
    require(isinstance(d,dict),"应为对象")
    for k in "id title subject topic goal reason note".split():
        require(isinstance(d.get(k),str) and d[k].strip(),"缺少有效字段 "+k)
    require(type(d.get("grade")) is int and 1<=d["grade"]<=7,"年级无效")
    require(bank.subject_name(d["subject"])!="信息科技" or d["grade"]>=3,"信息科技限三至七年级")
    require(d.get("period") in PERIODS and d.get("stage") in STAGES,"时段或阶段不匹配")
    require(type(d.get("minutes")) is int and 0<=d["minutes"]<=180,"预算无效")
    tasks=d.get('tasks')
    require(isinstance(tasks,list) and (not tasks if d["period"]=="无作业日" else bool(tasks)),"无作业日不能留任务，其他场景请提供任务")
    idx=bank.catalog();total=0;written=0;seen=set()
    for t in tasks:
        require(type(t.get("minutes")) is int and t["minutes"]>0,"请提供任务分钟数")
        total+=t['minutes']
        for k in "type stem submission answer rubric source".split():
            require(isinstance(t.get(k),str) and t[k].strip(),"缺少任务字段 "+k)
        require(t['stem'] not in seen,"重复题目");seen.add(t['stem'])
        require(not re.search('必须录|必须上传|家长签字|要求家长批改|手机打卡',t['submission']),"检查提交要求")
        oral=bool(re.search('口头|口述|口语|对话|朗诵|朗读|节奏|观察|表演|演唱|复述|背诵|劳动|动作|展示',t['type']))
        if not oral:written+=t['minutes']
        if d['grade']<=2 and d['period']!='课堂':
            require(oral and not re.search('抄写|写下|填写|书面交|练习本|习作|写一|写出|填空|写在|记录在',t['stem']+t['submission']),"低年级家庭作业须改为非书面")
        ids=re.findall(r'q-[a-f0-9]{20}',t['source'])
        require(ids or '原创' in t['source'],"请标明原创或给出可核对的题号")
        for key in ids:
            q=idx.get(key)
            require(q and (q['grade'],q['subject'])==(d['grade'],bank.subject_name(d['subject'])),"题号不存在或年级学科不符 "+key)
    require(total<=d["minutes"],"超出预算")
    if d['period']!='课堂' and 3<=d['grade']<=7:
        require(written+int(d.get('other_written',0))<=(60 if d['grade']<=6 else 90),"全科书面时间超过统筹上限")
    return total
if __name__=="__main__":
    for f in sys.argv[1:]:
        path=Path(f)
        for p in sorted(path.glob('*.json')) if path.is_dir() else [path]:
            c=json.loads(p.read_text(encoding='utf-8-sig'));print(p.name,c['subject'],validate(c),'分钟')

