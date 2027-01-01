"""Read-only offline retrieval. Every candidate requires a separate human decision."""
import argparse
import csv
import json
import math
import os
import re
import sys
import unicodedata
from collections import Counter, defaultdict
from pathlib import Path

HERE = Path(__file__).resolve().parent
KINDS = ('题型', '方法', '组件', '关系')
KNOWN = {'已验证': 1.0, '限定使用': .55, '待核验': 0.0}
TRACKS = {1: ('type_driven', 'constraint_driven', 'difficulty_driven', 'evidence_driven'),
          2: ('support', 'alternative', 'risk', 'omission'),
          3: ('solve_details', 'verify_patterns', 'writing_structure')}


def resolve_root(value=None):
    value = value if value is not None else os.environ.get('VAULT_ROOT')
    if not value or not str(value).strip():
        return None
    return (HERE / 'knowledge' if str(value) == '@bundled' else Path(value).expanduser()).resolve()


def filesystem_root(root):
    """Keep paths usable after a Windows junction expands to a long absolute path."""
    path = Path(root).resolve()
    if os.name == 'nt':
        raw = str(path)
        if raw.startswith('\\\\?\\'):
            return path
        if raw.startswith('\\\\'):
            return Path('\\\\?\\UNC\\' + raw[2:])
        return Path('\\\\?\\' + raw)
    return path


def safe_file(root, rel):
    p = (root / rel).resolve()
    if not p.is_relative_to(root) or not p.is_file():
        raise ValueError('索引文件缺失或路径超出知识库')
    return p


def index(root, kind):
    f = safe_file(root, '00-总导航/' + kind + '索引.tsv')
    with f.open(encoding='utf-8-sig', newline='') as stream:
        rows = list(csv.DictReader(stream, delimiter='\t'))
    if not rows:
        raise ValueError(kind + '索引为空')
    return rows


def norm(s):
    return unicodedata.normalize('NFKC', s).casefold()


def grams(s):
    s = re.sub(r'\s\s+', ' ', s.lower())
    return Counter(s[i:i+n] for n in (2, 3, 4) for i in range(len(s)-n+1))


class TFIDF:
    """Sparse sublinear TF-IDF, with the same smoothed IDF as the reference baseline."""
    def __init__(self, texts):
        docs = [grams(t) for t in texts]
        df = Counter(term for d in docs for term in d)
        self.idf = {k: 1 + math.log((1+len(docs))/(1+v)) for k,v in df.items()}
        self.postings = defaultdict(list)
        for i,d in enumerate(docs):
            for key,val in self.vector(d).items():
                self.postings[key].append((i,val))
        self.size = len(docs)

    def vector(self, counts):
        raw = {k:(1+math.log(n))*self.idf[k] for k,n in counts.items() if k in self.idf}
        scale = math.sqrt(sum(x*x for x in raw.values())) or 1
        return {k:t/scale for k,t in raw.items()}

    def score(self, query):
        scores = [0.0]*self.size
        for term,w in self.vector(grams(query)).items():
            for i,x in self.postings[term]:
                scores[i] += w*x
        return scores


def concept_set(s):
    s = norm(s)
    return {key for key,pattern in CONCEPTS if pattern.search(s)}


def lexicon():
    for line in (HERE/'concepts.txt').read_text('utf-8-sig').splitlines():
        if line.strip():
            parts = norm(line).split('|')
            yield parts[0], re.compile('|'.join(map(re.escape,parts)))


CONCEPTS = list(lexicon())
CONFLICTS = [(re.compile(a), re.compile(b)) for a,b in (
    line.split('\t') for line in (HERE/'conflicts.tsv').read_text('utf-8-sig').splitlines() if line
)]
NEG = re.compile(r'(?:无需|不需(?:要)?|不用|不做|不要|不考虑|不涉及|不判断|不拟合|不进行|排除掉|跳过)([^，。；,？?！!]+)')
WRITE = re.compile('论文|写作|撰写|图表|论证|报告|如何写|表述|如何呈现|叙述|章节|摘要|符号表|行文|重述|过渡衔接|交代|三线|同名异义')
TASK = re.compile('如何|怎样|怎么|可否|能否|是否|需要|能不能|一个|这个|我们|帮我|办法|进行|用什么|想要|问题|推荐|方法|模型|随便|一下|请问|什么|给出|一个|合适|最好|数学建模|建模|数据|分析|[^a-z0-9一-鿿]+')
# Negative requirements are conflict signals. Do not drop "未观测" or "缺失" as if
# they were a user instruction to exclude a topic.
def split_query(q):
    q = norm(q)
    return NEG.sub(' ',q), ' '.join(NEG.findall(q))


class Vault:
    def __init__(self, root):
        self.root = filesystem_root(root)
        self.data = {k:index(self.root,k) for k in KINDS}
        self.coverage = {k:len(v) for k,v in self.data.items()}
        all_cards = self.data['组件'] + self.data['方法'] + self.data['题型']
        self.rows = self.data['组件']
        self.paths = {r['path']:i for i,r in enumerate(all_cards)}
        if len(self.paths)!=len(all_cards):
            raise ValueError('索引含重复路径')
        for t in all_cards:
            if not t.get('name') or not t['path'].endswith('.md') or not (self.root/t['path']).resolve().is_relative_to(self.root):
                raise ValueError('索引缺少卡名或路径')
        self.nodes = all_cards
        self.edges = defaultdict(set)
        for e in self.data['关系']:
            a,b = self.paths[e['source_path']],self.paths[e['target_path']]
            if a!=b:
                self.edges[a].add(b)
        docs, heads, summaries = [], [], []
        for t in self.rows:
            for key in ('verification_status','quality_level','scope','recommendation','review_note'):
                if not t.get(key):
                    raise ValueError('组件索引缺少评级字段 '+key)
            docs.append(' '.join(t[k] for k in ('name','tags','scenario','trigger','core_mechanism')))
            heads.append(t['name']+' '+t['tags'])
            summaries.append(t['trigger']+' '+t['scenario'])
        self.primary = TFIDF(docs)
        self.title = TFIDF(heads)
        self.conditions = TFIDF(summaries)
        self.topics = TFIDF([' '.join(t.get(k,'') for k in ('name','tags','definition','scenario','signals'))
                             for t in all_cards[len(self.rows):]])
        self.concepts = [concept_set(s) for s in docs]
        self.strong = [concept_set(s) for s in heads]
        self.idf = {k: math.log((len(docs)+1)/(n+1))+1
                    for k,n in Counter(c for values in self.concepts for c in values).items()}
        self.heads = [norm(s) for s in heads]

    def search(self, query, k=3, mode='ranked', purpose='auto', exclude=(), focus='', with_graph=True):
        if mode not in ('baseline','hybrid','ranked') or purpose not in ('auto','write','solve'):
            raise ValueError('未知检索模式')
        if not query.strip() or not 1<=k<=20:
            raise ValueError('查询不能为空，返回数量应为 1 至 20')
        q,negative = split_query(query)
        restrictions = norm(query+' '+focus)
        focus,more_negative = split_query(focus)
        negative += ' '+more_negative
        negative = negative.strip()
        plain = self.primary.score(query)
        writing = purpose=='write' or (purpose=='auto' and WRITE.search(q))
        prohibited = set(exclude)
        def allowed(i):
            t = self.rows[i]
            return (t['verification_status'] in KNOWN and t['recommendation']!='排除'
                    and t['name'] not in prohibited and t['path'] not in prohibited
                    and not (purpose=='solve' and t['scope']=='写作表达')
                    and not (purpose=='write' and t['scope']!='写作表达'))
        valid = [i for i in range(len(self.rows)) if allowed(i)]
        if mode=='baseline':
            return [(i,plain[i],{}) for i in sorted(valid,key=lambda i:-plain[i]) if plain[i]>0][:k]
        if not re.search('[一-鿿]',q) and not concept_set(q) and not any(
                re.search(r'(?<![a-z0-9])'+re.escape(q.strip())+r'(?![a-z0-9])',s)
                for s in self.heads if len(q.strip())>=2):
            return []
        if len(TASK.sub('',q))<2 and not concept_set(q):
            return []
        title = self.title.score(q)
        cond = self.conditions.score(q+' '+focus)
        core = self.primary.score(q) if negative else plain
        neg = self.primary.score(negative) if negative else [0.0]*len(self.rows)
        exclude_concepts = concept_set(negative)-concept_set(q)
        topics = self.topics.score(q+' '+focus)
        concepts = concept_set(q+' '+focus) & self.idf.keys()
        mass = sum(self.idf[c] for c in sorted(concepts)) or 1
        detail,local = {},{}
        for i in valid:
            shared = sorted(concepts & self.concepts[i])
            sem = sum(self.idf[c]*(1 if c in self.strong[i] else .52) for c in shared)/mass
            sem *= min(1,len(shared)/2)
            lex = .75*core[i]+.15*title[i]+.10*cond[i]
            if not lex and not shared:
                continue
            value = lex+.125*sem
            detail[i] = {'text':lex,'semantic':sem,'matched':shared,'conditions':cond[i]}
            local[i] = value
        if not local:
            return []
        best = max(local.values())
        if mode=='ranked' and best<.036:
            return []
        seeds = sorted(local,key=lambda x:-local[x])[:8]
        votes = defaultdict(float)
        sources = {}
        def vote(i,x,j):
            if x>votes[i]:
                votes[i]=x
                sources[i]=self.nodes[j]['name']
        if with_graph:
            for j in seeds:
                for i in sorted(self.edges[j]):
                    if i in local:
                        vote(i,.052*local[j],j)
            n = len(self.rows)
            for j in sorted(range(len(topics)),key=lambda j:-topics[j])[:5]:
                if topics[j]<.025:continue
                for i in self.edges[j+n]:
                    if i in local:
                        vote(i,min(.014,.09*topics[j]),j+n)
            for i in local:
                for j in sorted(self.edges[i]):
                    if j>=n:
                        vote(i,min(.012,.075*topics[j-n]),j)
        scored=[]
        for i,x in local.items():
            t = self.rows[i]
            note=detail[i]
            graph=min(.16*x,votes[i])
            note.update(graph=graph,via=sources.get(i,''))
            score=x+graph
            if mode=='ranked':
                if x<max(.019,.16*best):
                    continue
                role = t['scope']=='写作表达'
                adjust = (1.13 if writing else .74) if role else 1.0
                conflict=bool(exclude_concepts & self.strong[i]) or neg[i]>max(.05,core[i]*1.25)
                for condition,card_terms in CONFLICTS:
                    if not condition.search(restrictions) or not card_terms.search(self.heads[i]):
                        continue
                    if '局部投影判定' in card_terms.pattern and re.search(r'先.{0,15}点.{0,20}再|同时.{0,8}点',q):
                        continue
                    conflict=True
                if conflict:
                    adjust *= .18
                if focus:
                    adjust *= 1+min(.20,cond[i])
                # Bounded tie-breaker. Unverified cards stay visible for review.
                quality = .012*int(t['quality_level'])/5+.022*KNOWN[t['verification_status']]
                score *= adjust*(1+quality)
                note.update(conflict=conflict,quality_bonus=quality,context_factor=adjust)
            scored.append((i,score,note))
        scored.sort(key=lambda x:-x[1])
        if mode=='ranked' and scored:
            scored=[s for s in scored if s[1]>=max(.024,.21*scored[0][1]) and not s[2]['conflict']]
        return scored[:k]

    def recommend(self, query, *, round_no=1, track=None, **options):
        if round_no not in TRACKS or (track and track not in TRACKS[round_no]):
            raise ValueError('检索方向与轮次不匹配')
        if track=='writing_structure':
            options['purpose']='write'
        hits=[]
        for i,score,reason in self.search(query,**options):
            t=self.rows[i]
            card=safe_file(self.root,t['path']).read_text('utf-8-sig')
            section=re.search(r'(?ms)^### (?:适用边界|失效边界|验证与适用边界|失败处理|易错点)\s*\n(.*?)(?=^##|\Z)',card)
            related = [self.nodes[j]['path'] for j in sorted(self.edges[i]) if j>=len(self.rows)]
            hits.append(dict(knowledge_id=t['path'], name=t['name'], score=round(score,6),
                             status=t['verification_status'],scope=t['scope'],quality_level=int(t['quality_level']),
                             related_topics=related,trigger=t['trigger'],review=t['review_note'],usage=t['recommendation'],
                             boundary=section[1].strip()[:220] if section else '需另核适用范围与失败条件',
                             reason={k:round(v,6) if isinstance(v,float) else v for k,v in reason.items()},
                             decision='pending_human_review'))
        match = self.topics.score(query)
        topics = {}
        for group,start in [('题型','20-'),('方法','30-')]:
            topics[group] = [self.nodes[len(self.rows)+j]['path']
                             for j in sorted(range(len(match)),key=lambda j:-match[j])
                             if match[j]>=.04 and self.nodes[len(self.rows)+j]['path'].startswith(start)][:3] if hits else []
        return dict(topic_candidates=topics,state='candidates' if hits else 'no_match',query=query,round=round_no,track=track,
                    coverage=self.coverage,adopted=[],can_change_route=False,results=hits)

def main():
    parser=argparse.ArgumentParser(description='仅检索候选，采用决定由人工复核。')
    parser.add_argument('query',nargs='?')
    parser.add_argument('--root',help='索引根目录或 @bundled。默认读取 VAULT_ROOT')
    parser.add_argument('--round',type=int,choices=tuple(TRACKS),default=1)
    parser.add_argument('--track',choices=sum(TRACKS.values(),()))
    parser.add_argument('--focus',default='',help='附加适用条件或可用输入')
    parser.add_argument('--purpose',choices=('auto','solve','write'),default='auto')
    parser.add_argument('--exclude',action='append',default=[],help='明确排除的卡名或索引路径，可重复')
    parser.add_argument('-k',type=int,default=3)
    parser.add_argument('--check',action='store_true')
    parser.add_argument('--out',type=Path,help='新建独立候选 JSON，不覆盖工作流审计文件')
    args=parser.parse_args()
    if not args.query and not args.check:
        parser.error('需要检索文本，或使用 --check')
    if args.out and (args.out.name.lower()=='vault_scan.json' or args.out.suffix.lower()!='.json'):
        parser.error('仅可写独立的候选 JSON')
    path=resolve_root(args.root)
    if path is None:
        result={'state':'skipped','reason':'VAULT_ROOT 未设置','results':[]}
    else:
        try:
            vault=Vault(path)
            if args.check:
                for t in vault.nodes:
                    safe_file(vault.root,t['path'])
                result={'state':'ready','coverage':vault.coverage}
            else:
                result=vault.recommend(args.query,k=args.k,track=args.track,focus=args.focus,
                                       round_no=args.round,purpose=args.purpose,exclude=args.exclude)
        except (OSError,KeyError,ValueError,csv.Error,TypeError) as exc:
            print(json.dumps({'state':'unavailable','reason':str(exc),'results':[]},ensure_ascii=False))
            return 2
    payload=json.dumps(result,ensure_ascii=False,indent=2)
    if args.out:
        try:
            args.out.parent.mkdir(exist_ok=True,parents=True)
            with args.out.open('x',encoding='utf8') as f:
                f.write(payload+'\n')
        except OSError as exc:
            parser.error(str(exc))
    print(payload)
    return 0


if __name__=='__main__':
    if hasattr(sys.stdout,'reconfigure'):
        sys.stdout.reconfigure(encoding='utf-8')
    sys.exit(main())
