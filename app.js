'use strict';

const byId = (id) => document.getElementById(id);
const copy = {
pt: {
  skip:'Pular para o conteúdo', eyebrow:'Laboratório autoral · Fase 10',
  intro:'Transforme sinais públicos em uma pauta de ação. Compare cenários e abra a evidência por trás de cada achado.',
  badge:'Demonstração sem coleta ao vivo · Casos registrados',
  controls:'Escolha um cenário', controlHelp:'Esta página não consulta os domínios nem os sistemas de IA. Para auditorias reais, use a CLI local.',
  scenario:'Cenário ativo', compare:'Fixar para comparação', compareHelp:'Até três casos. As linhas mostram a mesma dimensão; um dado ausente não equivale a zero.',
  compareTitle:'Comparação lado a lado', compareEmpty:'Selecione pelo menos dois cenários nas opções de comparação.',
  chosen:'selecionados de 3', maximum:'Limite de três cenários atingido. Desmarque um para incluir outro.',
  download:'Exportar JSON', visibility:'Descoberta em busca e IA', visibilityHelp:'Metadados, links e outros sinais do site são indicadores indiretos. Não comprovam indexação, ranking, citação ou recomendação.',
  protocol:'Protocolo de verificação manual', evidence:'Evidências e achados', types:'Tipo de evidência', dims:'Dimensão',
  all:'Todos', only:'achados neste filtro', none:'Nenhum achado corresponde a este filtro.',
  backlog:'Backlog de melhorias', backlogHelp:'Prioridade heurística por impacto e confiança, com ajuste de esforço. Não é previsão de retorno, tráfego ou receita.',
  backlogEmpty:'O cenário não contém ações sustentadas por achados suficientes.', footer:'Gabriel Santa Rosa · Portfólio pessoal · Nenhuma auditoria sobre a ValoraLab ou alteração de perfis reais.',
  source:'Origem', fixtureDownload:'Baixar HTML de referência', recorded:'Registro', http:'HTTP', noHttp:'HTTP não verificado', details:'Ver ação e critérios',
  method:'Método', action:'Ação', verification:'Verificar depois', confidence:'Confiança', impact:'Impacto potencial', effort:'Esforço estimado',
  notMeasured:'não medido', unknown:'não verificado', noValue:'Não informado', dimension:'Dimensão', reference:'Fonte do achado',
  observed:'Observado', derived:'Derivado', inference:'Inferência', unverified:'Não verificado',
  fixture:'Caso sintético · HTML de referência', live:'Coleta local registrada', recordedMode:'Relatório registrado', error:'Não foi possível abrir os relatórios incorporados.',
  high:'Alto', medium:'Médio', low:'Baixo', priority:'Prioridade', comparator:'Comparação', auditDate:'Coleta ou referência'
}, en: {
  skip:'Skip to content', eyebrow:'Personal lab · Phase 10',
  intro:'Turn public signals into a practical backlog. Compare cases and inspect the evidence behind each finding.',
  badge:'No live collection in this demo · Recorded cases',
  controls:'Choose a case', controlHelp:'This page does not query websites or AI systems. Use the local CLI for a live audit.',
  scenario:'Active case', compare:'Pin for comparison', compareHelp:'Up to three cases. Each row compares the same dimension; missing data is not zero.',
  compareTitle:'Side-by-side comparison', compareEmpty:'Select at least two cases in the comparison controls.',
  chosen:'selected out of 3', maximum:'Three cases selected. Uncheck one to add another.',
  download:'Export JSON', visibility:'Search and AI discovery', visibilityHelp:'Metadata, links and other site signals are indirect indicators. They do not prove indexing, ranking, citations or recommendations.',
  protocol:'Manual verification protocol', evidence:'Evidence and findings', types:'Evidence category', dims:'Dimension',
  all:'All', only:'findings in this filter', none:'No findings match this filter.',
  backlog:'Improvement backlog', backlogHelp:'Heuristic priority based on impact and confidence, adjusted for effort. Not a prediction of return, traffic or revenue.',
  backlogEmpty:'This case contains no actions supported by sufficient findings.', footer:'Gabriel Santa Rosa · Personal portfolio · No audit of ValoraLab or changes to live profiles.',
  source:'Source', fixtureDownload:'Download reference HTML', recorded:'Recorded', http:'HTTP', noHttp:'HTTP unverified', details:'View action and checks',
  method:'Method', action:'Action', verification:'Verify later', confidence:'Confidence', impact:'Potential impact', effort:'Estimated effort',
  notMeasured:'not measured', unknown:'unverified', noValue:'Not available', dimension:'Dimension', reference:'Finding source',
  observed:'Observed', derived:'Derived', inference:'Inference', unverified:'Unverified',
  fixture:'Synthetic case · Reference HTML', live:'Recorded local collection', recordedMode:'Recorded report', error:'Embedded reports could not be opened.',
  high:'High', medium:'Medium', low:'Low', priority:'Priority', comparator:'Comparison', auditDate:'Collection or reference date'
}};
const marketLabels = {
  website:['Site', 'Website'], search:['Busca', 'Search'], discovery:['Descoberta', 'Discovery'], technical:['Técnica', 'Technical'],
  accessibility:['Acessibilidade', 'Accessibility'], positioning:['Posicionamento', 'Positioning'], content:['Conteúdo', 'Content'],
  links:['Links', 'Links'], metadata:['Metadados', 'Metadata'], heading:['Títulos e estrutura', 'Headings'],
  'seo':['SEO', 'SEO'], 'visibility':['Visibilidade', 'Visibility'], 'crawl':['Rastreabilidade', 'Crawlability'], status:['Status','Status'],
  title:['Título', 'Title'], description:['Descrição', 'Description'], h1:['H1','H1'], lang:['Idioma','Language'],
  canonical:['Canônica','Canonical'], json_ld:['JSON-LD','JSON-LD'], internal_links:['Links internos','Internal links'],
  external_links:['Links externos','External links'], missing_alt:['Imagens sem alt','Images without alt'],
  unique_internal_links:['Links internos únicos','Unique internal links'], unique_external_links:['Links externos únicos','Unique external links'],
  image_count:['Imagens','Images'], html_bytes:['Tamanho do HTML','HTML size'], cta:['Chamadas para ação','Calls to action'],
  robots:['robots.txt','robots.txt'], sitemap:['Sitemap','Sitemap']
};
const PLATFORMS = ['Google', 'ChatGPT', 'Claude', 'Gemini', 'Perplexity'];
const TYPES = ['observed','derived','inference','unverified'];
const SUMMARIES_EN = {
  'HTML recebido, sem renderização':'HTML source received; not rendered',
  'HTML indisponível para análise':'HTML unavailable for analysis',
  'Triagem textual, não validação da mensagem':'Textual triage, not validation of messaging',
  'Proxy técnico; presença em terceiros não medida':'Technical proxy; external visibility not measured'
};
const state = { lang:'pt', current:'', compare:new Set(), classification:'', dimension:'' };
let dataset;

const tr = () => copy[state.lang];
function norm(val) {return String(val ?? '').normalize('NFD').replace(/[\u0300-\u036f]/g,'').trim().toLowerCase();}
function local(v) {if (v && typeof v === 'object' && !Array.isArray(v)) return v[state.lang] ?? v.pt ?? v.en ?? v['pt-BR'] ?? v; return v;}
function human(v) {
  v = local(v);
  if (v === null || v === undefined || v === '') return tr().noValue;
  if (typeof v === 'number') return new Intl.NumberFormat(state.lang === 'pt' ? 'pt-BR' : 'en-US').format(v);
  if (typeof v === 'boolean') return v ? (state.lang === 'pt' ? 'Sim' : 'Yes') : (state.lang === 'pt' ? 'Não' : 'No');
  if (Array.isArray(v)) return v.length ? v.map(human).join(' · ') : tr().noValue;
  if (typeof v === 'object') {
    return Object.entries(v).map(([k,val]) => nameOf(k)+': '+human(val)).join(' · ') || tr().noValue;
  }
  return String(v);
}
function nameOf(k) {
  const n = norm(k);
  const labels = Object.hasOwn(marketLabels,n) ? marketLabels[n] : null;
  if (labels) return labels[state.lang==='pt'?0:1];
  if (typeof k !== 'string') return human(k);
  return k.replace(/[_-]+/g,' ');
}
function grade(value) {
  const s=norm(local(value));
  if (typeof value === 'number' && Number.isFinite(value)) return Math.min(3, Math.max(0,value));
  if (['alto','alta','high','large'].includes(s)) return 3;
  if (['medio','media','medium','moderate'].includes(s)) return 2;
  if (['baixo','baixa','low','small'].includes(s)) return 1;
  return 0;
}
function gradeText(value) { const n=grade(value); return n===3?tr().high:n===2?tr().medium:n===1?tr().low:human(value); }
function textNode(tag, value, cls) { const n = document.createElement(tag); if (cls) n.className=cls; n.textContent=value; return n; }
function targetFor(u) {
  try {
    if (typeof u !== 'string' || !u.trim()) return null;
    const url = new URL(u);
    if (!['http:','https:'].includes(url.protocol) || url.username || url.password) return null;
    if (['localhost','127.0.0.1','[::1]'].includes(url.hostname)) return null;
    return url;
  } catch {return null;}
}
function linkFor(value, label, mode) {
  const url = targetFor(value);
  if (!url || url.hostname.endsWith('.test') || url.hostname.endsWith('.invalid')) return textNode('span', label || human(value),'source');
  // Fictional addresses are shown as provenance, but are never opened.
  if (['fixture','synthetic','synthetic_fixture'].includes(String(mode))) return textNode('span', label || human(value),'source');
  const a = textNode('a', label || url.href,'source'); a.href=url.href; a.target='_blank'; a.rel='noopener noreferrer'; return a;
}
function fixtureLink(filename) {
  if (typeof filename!=='string' || !/^fixture-[a-z0-9][a-z0-9-]{0,50}\.(?:txt|html)$/.test(filename)) return null;
  const el=textNode('a',tr().fixtureDownload,'source');el.href='./'+filename;el.download=filename;return el;
}
function cleanClassification(f) {return TYPES.includes(f?.classification)?f.classification:'unverified';}
function picked() {return dataset.scenarios.find(s=>s.id===state.current) || dataset.scenarios[0];}
function findings(r) {return Array.isArray(r.findings)?r.findings.filter(f=>f && typeof f==='object'):[];}
function labelCase(item) {return human(state.lang==='en'?(item.label_en ?? item.label):item.label);}
function pickRows(report) {
  return report?.dimensions && typeof report.dimensions==='object' && !Array.isArray(report.dimensions)?Object.entries(report.dimensions):[];
}
function dimensionValue(v) {
  if (!v || typeof v !== 'object' || Array.isArray(v) || !('summary' in v)) return human(v);
  let summary = state.lang==='en' ? v.summary_en ?? (typeof v.summary==='string' && Object.hasOwn(SUMMARIES_EN,v.summary) ? SUMMARIES_EN[v.summary] : v.summary) : v.summary_pt ?? v.summary;
  if (state.lang==='en' && typeof summary==='string') summary=summary.replace(/bloco\(s\) JSON-LD/,'JSON-LD block(s)').replace(/^(\d+) de (\d+) imagens sem atributo alt$/, '$1 of $2 images lack an alt attribute');
  return (v.status && TYPES.includes(v.status) ? tr()[v.status]+' · ' : '')+human(summary);
}
function modeName(mode) {
  if (['fixture','synthetic','synthetic_fixture'].includes(norm(mode))) return tr().fixture;
  if (['live','collected','cli'].includes(norm(mode))) return tr().live;
  return tr().recordedMode;
}
function option(value,label){const x=textNode('option',label);x.value=value;return x;}
function renderLabels() {
  const t=tr();
  document.documentElement.lang=state.lang==='pt'?'pt-BR':'en';
  document.querySelectorAll('[data-t]').forEach(e=>e.textContent=t[e.dataset.t]);
  byId('lang').textContent=state.lang==='pt'?'EN':'PT';
  byId('lang').setAttribute('aria-label',state.lang==='pt'?'English':'Português');
  byId('compare-region').setAttribute('aria-label',t.comparator);
}
function renderPicker() {
  const t=tr(), output=byId('scenario'), cmp=byId('compare-choices');
  output.replaceChildren(...dataset.scenarios.map(s=>option(s.id,labelCase(s)))); output.value=state.current;
  cmp.replaceChildren();
  for (const s of dataset.scenarios) {
    const lb=document.createElement('label');lb.className='choice';
    const cb=document.createElement('input');cb.type='checkbox';cb.value=s.id;cb.checked=state.compare.has(s.id);
    cb.addEventListener('change',()=>{
      if (cb.checked && state.compare.size>=3) { cb.checked=false; byId('limit').textContent=t.maximum; return; }
      if (cb.checked) state.compare.add(s.id); else state.compare.delete(s.id);
      refreshCompare();
    });
    lb.append(cb,textNode('span',labelCase(s)));cmp.append(lb);
  }
  refreshCompare();
}
function renderReport(item) {
  const t=tr(), r=item.report;
  byId('report-title').textContent=labelCase(item);
  const fields=[modeName(r.mode), t.recorded+': '+human(r.collected_at)];
  if (item.sector) fields.unshift(human(state.lang==='en'?(item.sector_en??item.sector):item.sector));
  if (r.mode !== 'fixture') { if (r.status) fields.push(t.http+' '+human(r.status)); else fields.push(t.noHttp); }
  byId('status').replaceChildren(...fields.map(x=>textNode('span',x,'pill')));
  byId('origin').replaceChildren(textNode('strong',t.source+': '),linkFor(r.url,undefined,r.mode));
  const reference=fixtureLink(r.fixture_file);
  if(reference)byId('origin').append(textNode('span',' · '),reference);
  byId('summary').replaceChildren(...pickRows(r).map(([k,v])=>{const n=textNode('div','','metric');n.append(textNode('b',nameOf(k)),textNode('span',dimensionValue(v)));return n;}));
  renderPlatforms(r);
  byId('classification').replaceChildren(option('',t.all),...TYPES.map(x=>option(x,t[x])));
  byId('classification').value=state.classification;
  const dimensions=[...new Set(findings(r).map(f=>typeof f.dimension==='string'?f.dimension:'').filter(Boolean))];
  if (!dimensions.includes(state.dimension))state.dimension='';
  byId('dimension').replaceChildren(option('',t.all),...dimensions.map(x=>option(x,nameOf(x))));
  byId('dimension').value=state.dimension;
  renderFindings(item);
  renderBacklog(item);
}
function renderPlatforms(r) {
  const t=tr(), supplied=r.visibility?.direct ?? r.visibility?.platforms ?? {};
  const platformBox=byId('platforms');
  platformBox.replaceChildren();
  for (const platform of PLATFORMS) {
    const raw = supplied[platform] ?? supplied[platform.toLowerCase()];
    const direct = raw && typeof raw === 'object' && raw.measured === true && raw.evidence && raw.collected_at;
    platformBox.append(textNode('span',platform+': '+(direct?human(raw.evidence)+' ('+human(raw.collected_at)+')':t.notMeasured),'platform'));
  }
  const fallback = state.lang==='pt'
    ? ['Registre consulta, plataforma, data, idioma e contexto da sessão.','Guarde a resposta exata e os links. Separe menção, citação e recomendação.','Identifique fontes próprias e independentes; indisponibilidade não é zero.','Repita sob o mesmo protocolo antes de interpretar uma mudança.']
    : ['Record the exact query, platform, date, language and session conditions.','Save the exact answer and links. Separate mentions, citations and recommendations.','Distinguish owned and independent sources; missing data is not zero.','Repeat under the same protocol before interpreting a change.'];
  const provided=Array.isArray(dataset.protocol)?dataset.protocol.filter(Boolean):[];
  const translated=provided.map(x=>typeof x==='object'?x[state.lang]??(state.lang==='pt'?x.text??x.label:null):state.lang==='pt'?x:null).filter(Boolean);
  byId('steps').replaceChildren(...(translated.length?translated:fallback).map(x=>textNode('li',human(x))));
}
function renderFindings(item) {
  const t=tr(),r=item.report;
  const items=findings(r).filter(f=>(!state.classification || cleanClassification(f)===state.classification) && (!state.dimension || f.dimension===state.dimension));
  const dest=byId('findings');dest.replaceChildren(); byId('finding-count').textContent=human(items.length)+' '+t.only+'.';
  if (!items.length) {dest.append(textNode('p',t.none,'hint'));return;}
  for (const f of items) {
    const article=textNode('article','','finding'), row=textNode('div','','meta');
    const ct=cleanClassification(f);row.append(textNode('span',t[ct],'badge '+ct));
    if (f.dimension)row.append(textNode('span',nameOf(f.dimension),'small'));
    article.append(row,textNode('h3',human(state.lang==='en'?(f.title_en??f.title):f.title)));
    if (f.evidence !== undefined && f.evidence !== null && f.evidence !== '') article.append(textNode('blockquote',human(state.lang==='en'?(f.evidence_en??f.evidence):f.evidence)));
    const ref=textNode('p','','small source');
    ref.append(textNode('strong',t.reference+': '),linkFor(f.url??r.url,undefined,r.mode));article.append(ref);
    const detail=document.createElement('details'), list=document.createElement('dl');
    detail.append(textNode('summary',t.details));
    const entries=[['method',f.method],['auditDate',f.collected_at??r.collected_at],['confidence',f.confidence,true],['impact',f.impact,true],['effort',f.effort,true],['action',f.action],['verification',f.verification]];
    for (const [k,val,g] of entries) if(val!==undefined&&val!==null&&val!=='') list.append(textNode('dt',t[k]),textNode('dd',g?gradeText(val):human(val)));
    if (list.children.length) {detail.append(list);article.append(detail);}
    dest.append(article);
  }
}
function refreshCompare() {
  const t=tr(), selected=dataset.scenarios.filter(s=>state.compare.has(s.id));
  for (const cb of byId('compare-choices').querySelectorAll('input')) cb.disabled=state.compare.size>=3 && !cb.checked;
  byId('limit').textContent=human(selected.length)+' '+t.chosen+'.'+(selected.length>=3?' '+t.maximum:'');
  byId('compare-empty').textContent=t.compareEmpty;
  byId('compare-empty').hidden=selected.length>=2;
  byId('compare-region').hidden=selected.length<2;
  if (selected.length<2) return;
  const tbl=byId('compare-table'),head=document.createElement('thead'),body=document.createElement('tbody');
  const hr=document.createElement('tr');hr.append(textNode('th',t.dimension),...selected.map(s=>textNode('th',labelCase(s))));
  for (const h of hr.children)h.scope='col';head.append(hr);
  const tableData=[
    [t.auditDate,selected.map(s=>s.report.collected_at)],
    [t.http,selected.map(s=>s.report.mode==='fixture' ? null : (s.report.status||null))]
  ];
  const keys=[...new Set(selected.flatMap(s=>pickRows(s.report).map(([k])=>k)))];
  tableData.push(...keys.map(k=>[nameOf(k),selected.map(s=>s.report?.dimensions?.[k])]));
  for (const [k,values] of tableData) {
    const row=document.createElement('tr'),h=textNode('th',k);h.scope='row';row.append(h,...values.map(v=>textNode('td',dimensionValue(v))));body.append(row);
  }
  tbl.replaceChildren(head,body);
}
function renderBacklog(item) {
  const t=tr(),priority=(f)=>grade(f.impact)*2+grade(f.confidence)-grade(f.effort);
  const work=findings(item.report).filter(f=>f.action && cleanClassification(f)!=='unverified')
    .sort((a,b)=>priority(b)-priority(a)||String(a.id??'').localeCompare(String(b.id??'')));
  const list=byId('backlog'), empty=byId('backlog-empty');list.replaceChildren();empty.textContent=t.backlogEmpty;empty.hidden=!!work.length;
  for(const f of work){
    const li=document.createElement('li'),score=priority(f);
    const level=score>=7?t.high:score>=4?t.medium:t.low;
    li.append(textNode('span',t.priority+': '+level,'badge priority'),textNode('div',human(state.lang==='en'?(f.title_en??f.title):f.title),'title'),textNode('div',human(f.action)));
    if(f.verification)li.append(textNode('div',t.verification+': '+human(f.verification),'prioritynote'));
    if(f.url||item.report.url) li.append(linkFor(f.url??item.report.url,undefined,item.report.mode));
    list.append(li);
  }
}
function exportJson(){
  const active=picked(), comparisons=dataset.scenarios.filter(s=>state.compare.has(s.id));
  const file={schema:'digital-presence-audit/v1',example_mode:true, active_case:active,comparison:comparisons,protocol:dataset.protocol??[]};
  const url=URL.createObjectURL(new Blob([JSON.stringify(file,null,2)+'\n'],{type:'application/json'}));
  const a=document.createElement('a');a.href=url;a.download='digital-presence-audit-'+String(active.id).replace(/[^a-z0-9_-]/gi,'-')+'.json';document.body.append(a);a.click();a.remove();setTimeout(()=>URL.revokeObjectURL(url),1000);
}
function init() {
  renderLabels();
  try {
    dataset=JSON.parse(byId('reports').textContent);
    if (!Array.isArray(dataset?.scenarios)) throw new TypeError('scenarios');
    dataset.scenarios=dataset.scenarios.filter(s=>s && typeof s.id==='string' && s.label && s.report && typeof s.report==='object');
    if (!dataset.scenarios.length) throw new TypeError('empty scenarios');
    if (!dataset.scenarios.some(s=>s.id===state.current)) state.current=dataset.scenarios[0].id;
    renderPicker();renderReport(picked());
  } catch(e) {
    byId('error').hidden=false;byId('error').textContent=tr().error;byId('download').disabled=true;
  }
}
byId('lang').addEventListener('click',()=>{state.lang=state.lang==='pt'?'en':'pt';init();});
byId('scenario').addEventListener('change',e=>{state.current=e.target.value;state.classification='';state.dimension='';renderReport(picked());});
byId('classification').addEventListener('change',e=>{state.classification=e.target.value;renderFindings(picked());});
byId('dimension').addEventListener('change',e=>{state.dimension=e.target.value;renderFindings(picked());});
byId('download').addEventListener('click',exportJson);
init();
