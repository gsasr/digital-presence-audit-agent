"""Local text classifier for CTA intent. No model downloads, network or page instructions."""
from collections import Counter
from math import log
import re
import statistics
import time
import unicodedata

# Small synthetic training rows; held-out reference cases are fixed separately below.
TRAIN = {
    "contact": [
        "agendar uma consulta", "fale com nossa equipe", "solicite orçamento",
        "marque uma conversa", "entre em contato", "combine uma demonstração",
        "agendar reunião com especialista", "conversar com vendas", "agende uma demonstração",
        "solicitar proposta comercial", "mande suas dúvidas para nossa equipe",
    ],
    "evidence": [
        "veja nosso estudo de caso", "consulte os resultados obtidos",
        "leia o relatório de impacto", "acesse o relatório anual", "explore o caso de sucesso",
        "confira depoimentos de clientes", "veja evidências de desempenho",
        "baixe o relatório de resultados", "consulte indicadores da operação",
    ],
    "generic": [
        "clique aqui", "saiba mais", "leia mais", "ver mais", "continuar",
        "descubra mais", "explore a página", "veja nossa história", "mais informações",
    ],
}

# Versioned reference labels. They are not observations of real websites.
GOLD = (
    ("Marque uma reunião com nosso especialista","contact"),
    ("Agendar demonstração técnica","contact"),
    ("Peça uma proposta comercial","contact"),
    ("Converse com nossa equipe de vendas","contact"),
    ("Solicite um orçamento personalizado","contact"),
    ("Fale com um consultor","contact"),
    ("Confira o relatório de impacto de 2025","evidence"),
    ("Consulte os indicadores públicos","evidence"),
    ("Baixe o estudo de caso regional","evidence"),
    ("Confira os depoimentos das organizações","evidence"),
    ("Leia os resultados do projeto-piloto","evidence"),
    ("Veja as evidências de desempenho","evidence"),
    ("Veja detalhes","generic"),
    ("Conheça a empresa","generic"),
    ("Clique para continuar","generic"),
    ("Descubra a nossa história","generic"),
    ("Mais informações sobre nós","generic"),
    ("Saiba como funciona","generic"),
)

def tokens(text):
    s = unicodedata.normalize("NFKD", text.casefold())
    return re.findall(r"[a-z]+", "".join(c for c in s if not unicodedata.combining(c)))

def rule(text):
    s = " ".join(tokens(text))
    if any(t in s for t in ("contato", "orcamento", "fale com", "agendar", "agende")):
        return "contact"
    if any(t in s for t in ("relatorio", "estudo de caso", "depoimentos")):
        return "evidence"
    return "generic"

def train_model(examples):
    words = {label:Counter(w for item in examples[label] for w in tokens(item)) for label in sorted(examples)}
    vocab = set().union(*(x.keys() for x in words.values()))
    priors = {k:log(len(examples[k])/sum(map(len, examples.values()))) for k in words}
    totals = {k:sum(words[k].values())+len(vocab) for k in words}
    def predict(text):
        xs = [w for w in tokens(text) if w in vocab]
        if not xs: return "generic"
        scores = {k:priors[k]+sum(log((words[k][w]+1)/totals[k]) for w in xs) for k in words}
        return max(scores, key=scores.__getitem__)
    return predict

def evaluate(repeats=25):
    model = train_model(TRAIN)
    ret={}
    for name, fn in (("rules",rule),("naive_bayes",model)):
        preds=[fn(t) for t,_ in GOLD]
        samples=[]
        for _ in range(repeats):
            start=time.perf_counter_ns()
            assert [fn(t) for t,_ in GOLD]==preds
            samples.append((time.perf_counter_ns()-start)/len(GOLD)/1000)
        errors=[{"text":t,"expected":g,"predicted":p} for (t,g),p in zip(GOLD,preds) if g!=p]
        ret[name]={"correct":len(GOLD)-len(errors),"total":len(GOLD),"errors":errors,
                   "median_us_per_case":round(statistics.median(samples),2),"repeat_consistent":True}
    return ret

if __name__=="__main__":
    import argparse, json
    parser=argparse.ArgumentParser()
    parser.add_argument("--classify",help="classify one supplied CTA locally; interpretation, not evidence")
    args=parser.parse_args()
    if args.classify is not None:
        print(json.dumps({"classification":"inference","rule":rule(args.classify),
                          "model":train_model(TRAIN)(args.classify)},ensure_ascii=False))
    else:
        print(json.dumps(evaluate(),ensure_ascii=False,indent=2))
