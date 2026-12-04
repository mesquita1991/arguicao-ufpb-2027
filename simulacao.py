"""Execução demonstrativa. 100% sintética; não usar em dados assistenciais.
Python 3, biblioteca padrão. python simulacao.py gera CSV e resultados.json.
"""
from pathlib import Path
import csv, json, math, collections
ROOT=Path(__file__).resolve().parent
Y,N,U='S','N','I' # sim, não, indeterminado; vazio só quando não aplicável
AC=('reducao','suspensao','interrupcao','atendimento')

def write_csv(name, rows):
    assert rows
    with (ROOT/name).open('w',encoding='utf-8-sig',newline='') as f:
        w=csv.DictWriter(f,fieldnames=list(rows[0]));w.writeheader();w.writerows(rows)

def read_csv(name):
    with (ROOT/name).open(encoding='utf-8-sig',newline='') as f:return list(csv.DictReader(f))

def AND(*vals):
    assert all(x in (Y,N,U) for x in vals)
    return N if N in vals else (U if U in vals else Y)
def OR(vals):
    vals=list(vals); assert all(x in (Y,N,U) for x in vals)
    return Y if Y in vals else (U if U in vals else N)

def classify(person, events):
    """Triagem de exercício: retorno principal, secundário, grupo.
    eventos contêm apenas estados de evidência, não causalidade farmacológica.
    Uma ação positiva é ação explicitamente atribuída ao evento pelo participante.
    """
    if person['elegivel']!=Y:return ('NE','NE','não elegível ou elegibilidade não confirmada')
    assert person['modulo_completo'] in (Y,N,U)
    if person['episodio_identificavel']!=Y:return ('NE','NE','episódio não identificável')
    other=[U] if person['modulo_completo']!=Y else []
    secondary=OR(other+[AND(e['nova_agravada'],e['temporalmente_elegivel']) for e in events])
    primary=OR(other+[AND(e['nova_agravada'],e['temporalmente_elegivel'],OR(e[a] for a in AC)) for e in events])
    group=('com repercussão' if primary==Y else ('indeterminado' if primary==U else ('sem manifestação' if secondary==N else ('manifestação sem repercussão' if secondary==Y else 'principal negativo; manifestação indeterminada'))))
    return primary,secondary,group

def wilson(x,n,z=1.959963984540054):
    if n==0:return None
    p=x/n; den=1+z*z/n; c=(p+z*z/(2*n))/den; r=z*math.sqrt(p*(1-p)/n+z*z/(4*n*n))/den
    return [round(max(0,c-r)*100,4),round(min(1,c+r)*100,4)]

def summarize(rows,field):
    c=collections.Counter(r[field] for r in rows); p,n,i=(c[k] for k in (Y,N,U)); total=p+n+i
    return dict(positivos=p,negativos=n,indeterminados=i,classificaveis=p+n,proporcao_pct=round(100*p/(p+n),4) if p+n else None,ic95_wilson_pct=wilson(p,p+n),extremos_pct=[round(100*p/total,4),round(100*(p+i)/total,4)] if total else None)

def generate():
    persons=[]; events=[]; flow=[]
    for k in range(1,101):
        id=f'F{k:03d}'
        if k<=60:status='entrevista_concluida'
        elif k<=68:status='elegivel_recusou'
        elif k<=78:status='inelegivel'
        elif k<=88:status='elegibilidade_nao_confirmada'
        else:status='nao_localizado'
        flow.append({'id_ficticio':id,'situacao_final':status})
    for k in range(1,61):
        id=f'F{k:03d}'; previous=k%3==0; old=previous and k%4==0; months=18 if old else (4 if previous else 0)
        dur=[21,65,160][(k-1)%3]; days=dur-(k%5); days=max(1,days)
        persons.append(dict(id_ficticio=id,elegivel=Y,episodio_identificavel=Y,modulo_completo=Y,uso_atual=N if previous else Y,uso_ultimos_12m=N if old else Y,meses_desde_ultima_dose=months,duracao_calendario_dias=dur,dias_efetivos=days,modalidade_assistencial='telemedicina' if k%4 else 'presencial',idade_anos=30+k%37,via='oral' if k%2 else 'oromucosa',diagnostico_documentado=Y,uso_efetivo=Y))
        def add(sym,nov,temp,actions,reason):
            e=dict(id_ficticio=id,id_evento=f'{id}-M{1+sum(a["id_ficticio"]==id for a in events):02d}',manifestacao=sym,nova_agravada=nov,temporalmente_elegivel=temp,**dict(zip(AC,actions)),observacao_ficticia=reason);events.append(e)
        if k<=24:
            # Alguns sintomas habituais, sem agravamento; não constituem o desfecho.
            if k%4==0:add('fadiga habitual',N,Y,[N]*4,'sem alteração do sintoma basal')
        elif k<=35:add('boca seca',Y,Y,[N]*4,'sem conduta atribuída')
        elif k<=52:
            a=[N]*4;a[(k-36)%4]=Y
            if k in (36,40,44,48,52):a[((k-36)%4+3)%4]=Y
            add('tontura',Y,Y,a,'participante atribui medida à manifestação')
            if a[2]==Y and persons[-1]['uso_atual']==Y:
                persons[-1].update(uso_atual=N,meses_desde_ultima_dose=4)
            if k in (39,45,51):add('sonolência',Y,Y,[U,N,N,N],'segunda manifestação; primeira já assegura positivo')
        elif k<=57:add('sonolência',Y,Y,[U,N,N,N],'manifestação confirmada, repercussão não esclarecida')
        else:add('tontura',U,U,[U,N,N,N],'novidade e período incertos; ação não esclarecida')
    write_csv('recrutamento_sintetico.csv',flow);write_csv('participantes_sinteticos.csv',persons);write_csv('manifestacoes_sinteticas.csv',events)

def analyze():
    people=read_csv('participantes_sinteticos.csv'); events=read_csv('manifestacoes_sinteticas.csv');flow=read_csv('recrutamento_sintetico.csv')
    ids=[p['id_ficticio'] for p in people];assert len(ids)==len(set(ids))==60
    assert len({x['id_evento'] for x in events})==len(events)
    assert all(e['id_ficticio'] in ids for e in events)
    assert all(int(p['dias_efetivos'])<=int(p['duracao_calendario_dias']) for p in people)
    assert all(p['uso_ultimos_12m']==(Y if int(p['meses_desde_ultima_dose'])<12 else N) for p in people), 'cenário usa meses inteiros não limítrofes'
    assert {r['id_ficticio'] for r in flow if r['situacao_final']=='entrevista_concluida'}==set(ids)
    by=collections.defaultdict(list)
    for e in events:by[e['id_ficticio']].append(e)
    rows=[]
    for p in people:
        a,b,g=classify(p,by[p['id_ficticio']]); rows.append(dict(**p,principal=a,secundario=b,grupo=g))
    outcomes=dict(principal=summarize(rows,'principal'),secundario=summarize(rows,'secundario'),recente=summarize([p for p in rows if p['uso_ultimos_12m']==Y],'principal'),atual=summarize([p for p in rows if p['uso_atual']==Y],'principal'),anterior=summarize([p for p in rows if p['uso_atual']==N],'principal'),grupos=dict(collections.Counter(r['grupo'] for r in rows)),fluxo=dict(collections.Counter(r['situacao_final'] for r in flow)),acoes={})
    for a in AC:
        vals=[]
        for p in rows:
            relevant=by[p['id_ficticio']]; v=OR(([U] if p['modulo_completo']!=Y else [])+[AND(e['nova_agravada'],e['temporalmente_elegivel'],e[a]) for e in relevant]);vals.append({a:v})
        outcomes['acoes'][a]=summarize(vals,a)
    assert outcomes['principal']['positivos']==17 and outcomes['principal']['negativos']==35 and outcomes['principal']['indeterminados']==8
    assert outcomes['secundario']['positivos']==33 and outcomes['secundario']['negativos']==24 and outcomes['secundario']['indeterminados']==3
    write_csv('classificacao_sintetica.csv',rows)
    (ROOT/'resultados_sinteticos.json').write_text(json.dumps(outcomes,indent=2,ensure_ascii=False)+'\n',encoding='utf-8')
    return outcomes

def tests():
    p={'elegivel':Y,'episodio_identificavel':Y,'modulo_completo':Y}
    def ev(a=Y,t=Y,actions=(Y,N,N,N)):return {'nova_agravada':a,'temporalmente_elegivel':t,**dict(zip(AC,actions))}
    cases=[(p,[],(N,N)),(p,[ev(N)],(N,N)),(p,[ev(Y,Y,(N,N,N,N))],(N,Y)),(p,[ev()],(Y,Y)),(p,[ev(Y,Y,(U,N,N,N))],(U,Y)),(p,[ev(U,U,(U,N,N,N))],(U,U)),(p,[ev(),ev(U,U,(U,N,N,N))],(Y,Y)),(p,[ev(Y,N)],(N,N)),({**p,'modulo_completo':N},[],(U,U)),({**p,'modulo_completo':N},[ev()],(Y,Y)),({**p,'episodio_identificavel':N},[],('NE','NE')),({**p,'elegivel':N},[],('NE','NE')),(p,[ev(U,Y,(N,N,N,N))],(N,U))]
    for person,events,expected in cases:assert classify(person,events)[:2]==expected,(person,events,expected)
    assert wilson(0,0) is None and [round(x,1) for x in wilson(30,60)]==[37.7,62.3]
    return len(cases)+2
if __name__=='__main__':
    n=tests(); generate(); r=analyze(); print(f'{n} testes unitários de classificação/cálculo aprovados.'); print(json.dumps(r,ensure_ascii=False,indent=2))
