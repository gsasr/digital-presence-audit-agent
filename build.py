"""Build a zero-dependency, reproducible demo from transparent synthetic fixtures."""
import argparse
import json
import os
from pathlib import Path

from audit import analyze
from model_eval import TRAIN, rule, train_model

HERE = Path(__file__).resolve().parent
DATA = [
    ("institution","Instituto Sementes","Educação e cultura","Education & culture","Consultar relatório"),
    ("b2b","Ponte Logística","Serviços B2B","B2B services","Agendar demonstração"),
    ("incomplete","Estúdio Horizonte","Serviços criativos","Creative services","Saiba mais"),
    ("technical","Oficina Prisma","Manutenção","Maintenance","Consultar catálogo"),
    ("comparison","Farol Energia","Energia","Energy","Solicitar orçamento"),
]
# A versioned fixture reference date, not a claim of external data collection.
FIXTURE_DATE = "2026-12-12T00:00:00Z"
PROTOCOL = [
 {"pt":"Antes de consultar, fixe tema, público, idioma, região, conta/sessão e cinco consultas (uma de marca e quatro sem marca).","en":"Before querying, fix topic, audience, language, region, account/session and five queries (one branded and four unbranded)."},
 {"pt":"Faça as consultas no Google e, quando disponíveis, em ChatGPT, Claude, Gemini e Perplexity. Grave data/hora, consulta, ferramenta, modo web e fonte. Não automatize nem contorne acesso.","en":"Run the queries in Google and, when available, ChatGPT, Claude, Gemini and Perplexity. Record timestamp, query, product, web mode and source. Do not automate or bypass access."},
 {"pt":"Separe posição no buscador, menção, link relacionado, citação que sustenta uma afirmação e recomendação explícita. Separe fonte própria de fonte independente.","en":"Separate search position, mention, related link, supporting citation and explicit recommendation. Keep owned and independent sources separate."},
 {"pt":"Registre indisponível como 'não verificado', nunca como zero. Compare somente amostras nas mesmas condições. Marcadores técnicos da página não provam indexação ou visibilidade.","en":"Record unavailable as not verified, never zero. Compare only under the same conditions. Technical page signals do not prove indexing or visibility."},
]
def payload():
    cta_model=train_model(TRAIN)
    cases=[]
    for key,brand,pt,en,cta in DATA:
        path=HERE/('fixture-'+key+'.txt')
        src=path.read_text()
        url=f'https://{key}.example/'
        report=analyze(src,url,collected_at=FIXTURE_DATE,mode='fixture')
        report['fixture_file']=f'fixture-{key}.txt'
        report['source_note']='Caso sintético versionado; data de referência do fixture, não coleta externa.'
        report['findings'].append(dict(id='cta-inference',dimension='content',classification='inference',
            title='Intenção provável da chamada para ação',url=url,
            evidence=f'Texto presente no fixture: {cta}. Classes propostas: modelo local {cta_model(cta)}; baseline {rule(cta)}.',
            method='Naive Bayes multinomial local, pré-calculado durante o build; exemplo didático.',
            impact='low',effort='low',confidence='low',
            action='Confirme se o texto indica ao leitor o que acontece depois do clique.',
            verification='Teste se um leitor entende a próxima ação sem conhecer a organização.'))
        cases.append(dict(id=key,label=brand,sector=pt,sector_en=en,report=report))
    return {'scenarios':cases,'protocol':PROTOCOL,'fixture_reference':FIXTURE_DATE}
def build(dest):
    text=(HERE/'template.html').read_text()
    app=(HERE/'app.js').read_text()
    assert text.count('/* REPORTS */')==1 and text.count('/* APP */')==1
    data=json.dumps(payload(),ensure_ascii=False,separators=(',',':')).replace('<','\\u003c')
    text=text.replace('/* REPORTS */',data).replace('/* APP */',app)
    dest.write_text(text)
if __name__=='__main__':
    p=argparse.ArgumentParser()
    p.add_argument('--out',type=Path,default=HERE/'index.html')
    args=p.parse_args()
    build(args.out)
