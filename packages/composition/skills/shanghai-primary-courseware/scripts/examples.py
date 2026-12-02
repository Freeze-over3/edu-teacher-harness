import argparse
import json
import re
from pathlib import Path

rows = json.loads((Path(__file__).resolve().parents[1] / 'references' / 'case-notes.json').read_text('utf8'))
parser = argparse.ArgumentParser(description='查读过的课件内页，默认优先上海。')
parser.add_argument('--id', help='直接查看一个原课例，例如 C021')
parser.add_argument('--subject')
parser.add_argument('--grade', default='')
parser.add_argument('--region', default='上海')
parser.add_argument('--topic', default='', help='课题词或教学动作，可用空格分开')
args = parser.parse_args()
if not (args.id or args.subject):
    parser.error('指定 --id 或 --subject')

def grade_num(s):
    m=re.search(r'([一二三四五六1-6])年级', s)
    return None if not m else (int(m[1]) if m[1].isdigit() else '一二三四五六'.index(m[1])+1)

def distance(s):
    a,b = grade_num(args.grade),grade_num(s)
    if a is not None and b is not None: return abs(a-b)
    if a and ('低年级' in s and a<=3 or '高年级' in s and a>=4): return 0.5
    return 8

if args.id:
    picks=[r for r in rows if r['id']==args.id.upper()]
else:
    terms=args.topic.split()
    combined_terms=('加与减','加减') if args.subject=='数学' and any(t in ('加法','减法') for t in terms) else ()
    candidates=[r for r in rows if r['subject']==args.subject]
    if args.region.startswith('上海') and grade_num(args.grade)==6:
        print('上海六年级属初中，下面仅列其他地区小学参考。')
        candidates=[r for r in candidates if r['region']!='上海']
    def score(r):
        return (sum(t in r['title'] for t in terms),sum(t in r['observation'] for t in terms),
                any(t in r['title'] for t in combined_terms),
                distance(r['grade'])<=1, args.region.rstrip('市') in r['region'], -distance(r['grade']))
    picks=[]
    seen=set()
    for r in sorted(candidates,key=score,reverse=True):
        family=re.sub(r'（第[^）]*课时）','',r['title'])
        if family in seen:continue
        picks.append(r)
        seen.add(family)
        if len(picks)==4: break
    if picks and all(args.region.rstrip('市') not in r['region'] for r in picks):
        print('以下为其他地区的同科参考，使用时核对本班教材。')
    if terms and not any(any(t in r['title'] or t in r['observation'] for t in terms) for r in picks):
        if any(any(t in r['title'] for t in combined_terms) for r in picks):
            print('已列出以“加与减”或“加减”为题的相关课例，可对照页码查看具体教学动作。')
        else:
            print('未找到这些关键词的直接匹配，以下为同科课例。')
for r in picks:
    print(f"{r['id']}  {r['region']} · {r['grade']} · {r['subject']}  {r['title']}")
    op=r['opening']
    print('开场1–3页',op['sequence'], '首个明确学生任务：'+(f"第{op['actionPage']}页" if op['actionPage'] else '前三页未见'))
    print('实看页', '、'.join(map(str,r['readPages'])), r['observation'])
    print(r['source'], '\n')
if not picks:print('没有相应课例。')
