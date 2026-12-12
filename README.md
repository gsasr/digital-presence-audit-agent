# Digital Presence Audit Agent
Gabriel Santa Rosa · Applied AI Portfolio · Fase 10

[Demo pública](https://gsasr.github.io/digital-presence-audit-agent/)

## Português

Uma ferramenta para transformar **evidência de página** em um backlog verificável. A demo compara até três de cinco organizações fictícias contra as mesmas dimensões. É estática: não coleta, rastreia, submete formulários nem mede resultados em serviços externos. Os domínios `.example` são reservados; a evidência é verificável nos HTMLs versionados em `fixture-*.txt`. A data exibida em cada caso é a data de referência do fixture, não uma coleta externa. Exporte o relatório em JSON para guardar a evidência, o método e as ressalvas.

A CLI analisa somente HTML público ou uma captura local fornecida, sem navegador nem JavaScript. No modo de rede aceita até três domínios HTTPS, verifica robots e sitemap quando possível e registra indisponibilidade sem inventar dados. Não testa segurança, não entra em contas, não faz varredura de links nem mede desempenho real de usuários. Estrutura, alt, título e afins são checagens limitadas; não equivalem a conformidade de acessibilidade, posição no Google ou presença em respostas de IA. Os rankings/citações nas plataformas permanecem **não verificados**; veja o protocolo manual na demo. O modelo local classifica o texto de CTA, não atribui reputação nem gera fatos.

## English

Turn **page evidence** into a verifiable backlog. The static demo compares up to three of five fictional organisations. Reserved `.example` domains label reproducible snapshots tracked in `fixture-*.txt`. No live crawling, sign-in, tracking, forms or external measurement takes place in the browser. The local CLI works on public HTML only, without a browser or JavaScript execution. Technical signals and estimated priorities are not rankings, causal findings, accessibility certification, or independently measured discoverability. Use the in-demo protocol for real platform observations.

## Reproduzir / Reproduce

```bash
python build.py
python -m unittest discover -v
python model_eval.py
python model_eval.py --classify "Agendar demonstração"
python audit.py https://b2b.example/ --html fixture-b2b.txt --collected-at 2026-12-12T00:00:00Z -o relatorio.json
# Use domínio público próprio/autorizado em auditoria ao vivo:
# python audit.py https://seu-dominio-publico.tld/ -o relatorio.json
```

- `audit.py`: Python stdlib collector and transparent audit rules.
- `fixture-*.txt`: original synthetic HTML sources. Synthetic pages are not published audit targets.
- `model_eval.py`: locally trained multinomial Naive Bayes for one bounded classification task; rule baseline and separate held-out reference set.
- `model-results.json`: recorded accuracy, mistakes, timing and repeated-run consistency.
- `template.html`, `app.js`, `build.py`: deterministic static build; `index.html` is the GitHub Pages entry point.
- `test_audit.py`, `test_release.py`: reproducibility, extraction, limitations and release checks.

## Avaliação / Evaluation

Em 18 frases sintéticas rotuladas, o modelo local acertou 17 e a baseline de palavras-chave acertou 12. “Veja detalhes” foi classificado como evidência pelo modelo, embora seja genérico. Isso sustenta uma experiência com classificação de CTA, não uma conclusão sobre outros setores, textos reais ou modelos de IA em geral. O ranking de prioridades e os achados técnicos continuam baseados em regras; a saída do modelo é rotulada como **inferência**, com confiança baixa. A medição de latência é local, com 25 repetições do mesmo lote, e não prevê latência de rede. Nada é enviado a uma API.

## Referências metodológicas / Method references

- [Google Search Central: AI features and your website](https://developers.google.com/search/docs/appearance/ai-features): requisitos técnicos e limites de interpretação de sinais indiretos.
- [Google Search Central: robots.txt](https://developers.google.com/search/docs/crawling-indexing/robots/intro): rastreamento não é indexação.
- [W3C WAI: Easy Checks](https://www.w3.org/WAI/test-evaluate/preliminary/): inspeção básica, não auditoria completa de acessibilidade.

Projeto de portfólio pessoal, sem dados de clientes, repositórios privados ou propriedade intelectual da ValoraLab.
