// Execute the bundled dashboard JavaScript with a minimal DOM. Real-browser checks run separately.
const fs=require('fs'),vm=require('vm'),assert=require('node:assert/strict');
class Element {
 focus(){this.focused=true;}
 constructor(){this.value='';this.children=[];this.handlers={};this.style={};this.attributes={};}
 append(...items){this.children.push(...items);} replaceChildren(...items){this.children=items;}
 setAttribute(k,v){this.attributes[k]=String(v);} setCustomValidity(v){this.validityMessage=v;}
 addEventListener(k,v){this.handlers[k]=v;} add(o){this.children.push(o);} click(){this.handlers.click?.();} remove(){}
}
const html=fs.readFileSync('results/dashboard.html','utf8'),elements=new Map();
for(const [,name] of html.matchAll(/id="([^"]+)"/g))elements.set(name,new Element());
const location={hash:'',pathname:'/dashboard.html',search:''};let downloaded;
const context={console,Intl,Date,URLSearchParams,location,history:{replaceState(a,b,url){location.hash=url.includes('#')?'#'+url.split('#')[1]:'';}},window:{addEventListener(){}},Option:function(text,value){this.text=text;this.value=value;},Blob:class{constructor(parts){this.parts=parts;}},URL:{createObjectURL(b){downloaded=b;return 'blob:test';},revokeObjectURL(){}},setTimeout(){},document:{body:new Element(),getElementById(name){assert(elements.has(name),name);return elements.get(name);},createElement(){return new Element();}}};
vm.createContext(context);vm.runInContext(html.match(/<script>([\s\S]*?)<\/script>/)[1],context);
const run=s=>vm.runInContext(s,context),get=name=>elements.get(name);
assert.equal(get('release-count').textContent,'1,400');
const process=run('notices[0].ocid');get('process').value=process.toUpperCase();get('process-match').value='exact';run('update()');
assert(run('visibleNotices.length')>0);assert(run('visibleNotices.every(r=>r.ocid.toLowerCase()===id("process").value.toLowerCase())'));
get('process').value=process.slice(0,-1);run('update()');assert.equal(get('release-count').textContent,'0');
get('reset').click();assert.equal(get('release-count').textContent,'1,400');
console.log('Exact process matching, case handling and reset passed.');

get('activity').value='repeat';run('update()');assert.equal(run('new Set(visibleNotices.map(r=>r.ocid)).size'),76);
assert(run('visibleNotices.every(r=>visibleNotices.filter(x=>x.ocid===r.ocid).length>1)'));
assert(location.hash.includes('activity=repeat'));get('reset').click();
console.log('Repeated-process discovery uses the selected matching population.');

get('page-size').value='100';run('update()');assert.equal(get('notices').children.length,100);
get('last-page').click();assert.equal(get('page-status').textContent,'1,301–1,400 of 1,400 notices');assert.equal(get('next').disabled,true);
get('first-page').click();assert.equal(get('previous').disabled,true);get('reset').click();assert.equal(get('notices').children.length,25);
console.log('Page sizes, first/last navigation and reset passed.');

assert.deepEqual(Array.from(run('dateBucket("2025-07-06","week")')),['2025-06-30','2025-07-06']);
assert.deepEqual(Array.from(run('dateBucket("2024-02-29","month")')),['2024-02-01','2024-02-29']);
get('date-group').value='month';run('update()');assert.equal(get('dates').children.reduce((n,r)=>n+Number(r.children[2].textContent.replaceAll(',','')),0),1400);
get('dates').children[0].children[0].click();assert(get('to').value>=get('from').value);get('reset').click();
console.log('UTC week/month aggregation preserves totals and drills into complete periods.');

get('sample').click();const fullHistory=run('visibleHistory.length');get('history').children[0].children[0].children[0].click();assert(run('visibleHistory.length')<=fullHistory);assert(get('asof').value);
get('clear-cutoff').click();assert.equal(run('visibleHistory.length'),fullHistory);assert.equal(get('clear-cutoff').disabled,true);get('reset').click();
console.log('History publication timestamps set inclusive cutoffs and restore cached history.');

get('sample').click();assert.equal(get('history').children[0].children[3].textContent,'—');
assert.equal(get('history').children.length,run('visibleHistory.length'));
assert(get('history').children.slice(1).every(row=>Number(row.children[3].textContent)>=0));
get('history').children[0].children[0].children[0].click();assert.equal(get('history').children[0].children[3].textContent,'—');get('reset').click();
console.log('Cached-history gaps stay non-negative and respect the selected cutoff.');

get('tag').value='tender';run('update()');get('export-analysis').click();const analysis=JSON.parse(downloaded.parts.join(''));
assert.equal(analysis.schema_version,1);assert.equal(analysis.sample.bundled_releases,1400);assert.equal(analysis.filters.tag,'tender');
assert.equal(analysis.matching_notices.length,run('visibleNotices.length'));assert(analysis.matching_notices.every(r=>r.tag.includes('tender')&&!('time' in r)));
get('notice').value='no-such-notice';run('update()');assert.equal(get('export-analysis').disabled,true);get('reset').click();
console.log('Analysis JSON preserves source records, matching order and filter context.');

get('scope').value='cutoff';run('update()');assert.equal(run('visibleNotices.length'),0);assert(get('status').textContent.includes('Set As of'));
get('asof').value=run('notices[0].time.slice(0,-1)');run('update()');assert(run('visibleNotices.length')>0);
assert(run('visibleNotices.every(row=>Date.parse(row.time)<=Date.parse(id("asof").value+"Z"))'));
get('export-analysis').click();assert.equal(JSON.parse(downloaded.parts.join('')).filters.scope,'cutoff');get('reset').click();assert.equal(run('visibleNotices.length'),1400);
console.log('Historical matching scope requires a cutoff and includes boundary timestamps without future records.');


get('reset').click();assert.equal(run('visibleProcesses.length'),1311);assert.equal(run('visibleProcesses.reduce((n,r)=>n+r.count,0)'),1400);assert.equal(get('process-summary').children.length,20);
get('export-processes').click();assert.equal(downloaded.parts.join('').split('\r\n').length,1313);
get('process-summary').children[0].children[0].children[0].click();assert.equal(get('process-match').value,'exact');assert.equal(run('visibleProcesses.length'),1);get('reset').click();
console.log('Process overview conserves notice counts and exports all matching processes.');

get('tag').value='tender';get('exclude-tag').value='tender';run('update()');assert.equal(run('visibleNotices.length'),0);assert(get('status').textContent.includes('both included and excluded'));
get('tag').value='';run('update()');assert(run('visibleNotices.every(row=>!row.tag.includes("tender"))'));assert(location.hash.includes('exclude-tag=tender'));get('reset').click();assert.equal(run('visibleNotices.length'),1400);
console.log('Excluded tags remove multi-tag notices and explain conflicting tag choices.');

get('sample').click();get('earlier-cutoff').click();const latestCutoff=get('asof').value;assert(latestCutoff);assert.equal(get('later-cutoff').disabled,true);
get('earlier-cutoff').click();assert(get('asof').value<latestCutoff);get('later-cutoff').click();assert.equal(get('asof').value,latestCutoff);
get('sample').click();assert.equal(get('asof').value,latestCutoff);assert(run('visibleHistory.every(row=>Date.parse(row.time)<=Date.parse(id("asof").value+"Z"))'));get('reset').click();
console.log('Cutoff navigation follows distinct cached times and sample selection preserves historical bounds.');

get('tag').value='tender';get('sort').value='latest';run('update()');assert.equal(get('active-filters').children.length,2);
get('active-filters').children.find(b=>b.textContent.startsWith('Notice tag:')).click();assert.equal(get('tag').value,'');assert.equal(get('sort').value,'latest');
get('scope').value='cutoff';get('asof').value='2025-07-01T00:00:00';run('update()');get('active-filters').children.find(b=>b.textContent.startsWith('History cutoff UTC:')).click();assert.equal(get('scope').value,'cutoff');assert.equal(run('visibleNotices.length'),0);get('reset').click();
console.log('Individual filter removal preserves other settings and historical cutoff guards.');

get('export-analysis').click();const sourcedAnalysis=JSON.parse(downloaded.parts.join(''));assert.match(sourcedAnalysis.sample.sha256,/^[a-f0-9]{64}$/);assert(get('source-info').textContent.includes(sourcedAnalysis.sample.sha256));
console.log('Analysis exports identify the exact embedded notice sample.');

get('tag').value='tender';run('update()');get('export-analysis').click();const savedView=JSON.parse(downloaded.parts.join(''));get('reset').click();
vm.runInContext('restoreAnalysis',context)(savedView);assert.equal(get('tag').value,'tender');
assert.throws(()=>vm.runInContext('restoreAnalysis',context)({...savedView,sample:{sha256:'wrong'}}));assert.equal(get('tag').value,'tender');
assert.throws(()=>vm.runInContext('restoreAnalysis',context)({...savedView,filters:{...savedView.filters,asof:'2025-02-30T12:00'}}));
assert.throws(()=>vm.runInContext('restoreAnalysis',context)({...savedView,filters:{...savedView.filters,scope:'cutoff',asof:''}}));get('reset').click();
console.log('Saved-view restore validates identity and dates before changing any filters.');

const aggregate=run('chartCountRows()');assert.equal(aggregate.filter(row=>row[0]==='publication').reduce((n,row)=>n+row[4],0),1400);assert(aggregate.filter(row=>row[0]==='tag').reduce((n,row)=>n+row[4],0)>=1400);
get('date-group').value='month';run('update()');const monthlyCounts=run('chartCountRows().filter(row=>row[0]==="publication")');assert(monthlyCounts.every(row=>row[2].endsWith('-01')));get('export-aggregates').click();assert(downloaded.parts.join('').includes('Sample SHA-256'));get('reset').click();
console.log('Aggregate exports conserve publication counts and retain overlapping tag semantics.');

let printCalls=0;context.window.print=()=>printCalls++;get('print-view').click();assert.equal(printCalls,1);
get('next').click();assert(get('print-note').textContent.includes('26–50'));assert(get('print-note').textContent.includes('not just this notice page'));get('first-page').click();
console.log('Print reports retain the current notice-page boundary and distinguish complete chart totals.');


get('reset').click();const selectedProcess=get('notices').children[0].children[1].children[0].textContent;
get('notices').children[0].children[1].children[0].click();assert.equal(get('process-match').value,'exact');
assert(run('visibleNotices.every(row=>row.ocid===id("process").value)'));assert.equal(get('process').value,selectedProcess);get('reset').click();
console.log('Notice process links select exact identity consistently with process summaries.');

const frequency=run('processFrequency(visibleProcesses)');assert.equal(frequency.reduce((n,r)=>n+r.processes,0),1311);assert.equal(frequency.reduce((n,r)=>n+r.total,0),1400);
assert.equal(frequency.find(r=>r.releases===1).processes,1235);get('export-frequency').click();assert(downloaded.parts.join('').includes('Sample SHA-256'));
get('notice').value='no-such-notice';run('update()');assert.equal(get('frequency').children.length,0);assert.equal(get('export-frequency').disabled,true);get('reset').click();
console.log('Process-frequency buckets partition matching processes and conserve release totals.');

get('process-last').click();assert.equal(get('process-summary').children.length,11);assert.equal(get('process-next').disabled,true);assert(get('process-summary-status').textContent.includes('1301–1311'));
assert(get('print-note').textContent.includes('1301–1311'));get('process-first').click();assert.equal(get('process-previous').disabled,true);
get('process-last').click();get('tag').value='tender';run('update()');assert(get('process-summary-status').textContent.includes('Showing 1–'));get('reset').click();
console.log('Process summary pagination reaches the complete ranked population and resets after filtering.');

assert.equal(run('tagCombinations(visibleNotices).reduce((n,r)=>n+r.count,0)'),1400);
assert.equal(run('tagCombinations(visibleNotices)[0].count'),778);
const combinationFn=run('tagCombinations'),uniqueCombinations=combinationFn([{tag:['a','b','a']},{tag:['b','a']},{tag:[]}]);assert.equal(uniqueCombinations.length,2);assert.equal(uniqueCombinations[0].count,2);
get('export-combinations').click();assert(downloaded.parts.join('').includes('Tags JSON'));get('exclude-tag').value='award';run('update()');assert.equal(run('tagCombinations(visibleNotices).some(row=>row.tags.includes("award"))'),false);get('reset').click();
console.log('Tag combinations partition notices once and handle duplicate, reordered and empty tag sets.');

get('release-view').value='latest';run('update()');assert.equal(run('visibleNotices.length'),1311);assert.equal(run('new Set(visibleNotices.map(r=>r.ocid)).size'),1311);
get('scope').value='cutoff';get('asof').value=run('notices[0].time.slice(0,-1)');run('update()');assert(run('visibleNotices.every(r=>r.time<=id("asof").value+"Z")'));
const latestFn=run('latestAvailable'),past=[{ocid:'p',id:'a',time:'2025-01-01',tag:['tender']},{ocid:'p',id:'b',time:'2025-02-01',tag:['award']},{ocid:'p',id:'c',time:'2025-02-01',tag:['award']}];assert.equal(latestFn(past)[0].id,'c');assert.equal(latestFn(past).filter(r=>r.tag.includes('tender')).length,0);
get('export-analysis').click();assert.equal(JSON.parse(downloaded.parts.join('')).filters['release-view'],'latest');get('reset').click();assert.equal(run('visibleNotices.length'),1400);
console.log('Latest-release views choose a deterministic source row before filters and respect historical availability.');

const historyFn=run('historyDiagnostics'),historyDifference=historyFn([{id:'a',time:'2025-01-01T00:00:00Z',tag:['a','b']},{id:'b',time:'2025-01-01T00:00:00Z',tag:['b','c','c']}]);assert.equal(historyDifference[0].hours,0);assert.deepEqual(Array.from(historyDifference[0].added),['c']);assert.deepEqual(Array.from(historyDifference[0].removed),['a']);
get('sample').click();assert.equal(get('history-diagnostics').children.length,run('visibleHistory.length-1'));get('export-history-diagnostics').click();assert(downloaded.parts.join('').includes('Sample SHA-256'));
get('history').children[0].children[0].children[0].click();assert.equal(get('history-diagnostics').children.length,0);assert.equal(get('export-history-diagnostics').disabled,true);get('reset').click();
console.log('History diagnostics compare only consecutive cached releases at the exact process cutoff.');

get('tag').value='tender';run('update()');get('sort').value='latest';run('update()');run('update()');get('undo-filters').click();assert.equal(get('tag').value,'tender');assert.equal(get('sort').value,'');assert.equal(get('undo-filters').disabled,true);
get('scope').value='cutoff';get('asof').value='2025-07-01T00:00:00';run('update()');get('reset').click();get('undo-filters').click();assert.equal(get('scope').value,'cutoff');assert.equal(get('asof').value,'2025-07-01T00:00:00');assert(run('visibleNotices.every(r=>Date.parse(r.time)<=Date.parse(id("asof").value+"Z"))'));get('reset').click();
console.log('One-step undo restores complete filter context and cutoff guards without recording duplicate events.');

get('scope').value='cutoff';run('update()');assert.equal(get('latest-week').disabled,true);
get('asof').value=run('notices[0].time.slice(0,-1)');run('update()');get('latest-week').click();assert.equal(get('to').value,run('notices[0].time.slice(0,10)'));assert(run('visibleNotices.length')>0);assert(run('visibleNotices.every(r=>Date.parse(r.time)<=Date.parse(id("asof").value+"Z"))'));
get('latest-month').click();const presetSpan=(Date.parse(get('to').value)-Date.parse(get('from').value))/86400000;assert.equal(presetSpan,29);get('reset').click();
console.log('Latest-day presets anchor to the latest available historical publication and reject missing cutoffs.');

get('reset').click();get('release-view').value='latest';get('release-view').handlers.change();assert.equal(get('release-count').textContent,'1,311');assert(location.hash.includes('release-view=latest'));
get('release-view').value='';get('release-view').handlers.input();assert.equal(get('release-count').textContent,'1,400');
for(const name of run('filterNames')){assert.equal(typeof get(name).handlers.input,'function',name);assert.equal(typeof get(name).handlers.change,'function',name);}
console.log('Every declared filter responds to browser input/change events, including the latest-release selector.');


get('reset').click();get('release-view').value='latest';run('update()');
for(const group of ['', 'week', 'month']){get('date-group').value=group;run('update()');const dateLabels=get('dates').children.map(row=>row.children[0].textContent);assert.deepEqual(dateLabels,dateLabels.slice().sort());}
get('reset').click();console.log('Latest-release publication charts retain chronological order at every date grouping.');

const exactNotice=run('notices[0].id');get('notice').value=exactNotice.toUpperCase();get('notice-match').value='exact';get('notice-match').handlers.change();assert(run('visibleNotices.length')>0);assert(run('visibleNotices.every(row=>row.id.toLowerCase()===id("notice").value.toLowerCase())'));
get('notice').value=exactNotice.slice(0,-1);get('notice').handlers.input();assert.equal(get('release-count').textContent,'0');get('reset').click();assert.equal(get('notice-match').value,'');
console.log('Exact notice-ID search rejects partial identifiers and participates in reset/bookmark state.');

get('reset').click();const chosenNotice=run('visibleNotices[0]');get('notices').children[0].children[2].children[0].click();assert(get('inspection-status').textContent.includes(chosenNotice.id));get('export-notice').click();const noticeEvidence=JSON.parse(downloaded.parts.join(''));assert.equal(noticeEvidence.release.id,chosenNotice.id);assert.equal(noticeEvidence.release.ocid,chosenNotice.ocid);assert(!('time' in noticeEvidence.release));assert.equal(noticeEvidence.sample_sha256,run('sourceInfo.sha256'));
get('inspection-next').click();assert(get('inspection-status').textContent.includes('release 2 of'));get('notice').value='no-such-notice';get('notice').handlers.input();assert.equal(get('export-notice').disabled,true);assert.equal(get('notice-json').textContent,'');get('reset').click();
console.log('Notice inspection and evidence exports preserve composite identity and clear excluded records.');

const afterFirst=run('notices[0].time.slice(0,-1)');get('published-after').value=afterFirst;get('published-after').handlers.input();assert(run('visibleNotices.length')>0);assert(run('visibleNotices.every(row=>Date.parse(row.time)>Date.parse(id("published-after").value+"Z"))'));
get('scope').value='cutoff';get('asof').value=afterFirst;get('scope').handlers.change();assert.equal(get('release-count').textContent,'0');get('reset').click();assert.equal(get('published-after').value,'');
console.log('Exclusive publication lower bounds combine with inclusive historical cutoffs without boundary leakage.');

get('reset').click();const shortlistFirst=run('visibleNotices[0]'),shortlistSecond=run('visibleNotices.find(row=>row.ocid!==visibleNotices[0].ocid)');vm.runInContext('inspectNotice',context)(shortlistFirst);get('shortlist-add').click();get('shortlist-add').click();assert.equal(get('shortlist').children.length,1);vm.runInContext('inspectNotice',context)(shortlistSecond);get('shortlist-add').click();assert.equal(get('shortlist').children.length,2);
get('notice').value='no-such-notice';get('notice').handlers.input();assert.equal(get('shortlist').children.length,2);assert(get('shortlist').children.every(row=>row.children[1].textContent===0));get('export-shortlist').click();assert.equal(downloaded.parts.join('').split('\r\n').length,4);get('reset').click();get('shortlist-clear').click();assert.equal(get('shortlist').children.length,0);
console.log('Shortlists deduplicate process IDs and recompute counts without leaking excluded releases.');

get('reset').click();get('tag').value='tender';get('tag').handlers.change();get('export').click();const evidenceCsv=downloaded.parts.join('');assert(evidenceCsv.includes('Query settings JSON'));assert(evidenceCsv.includes(run('sourceInfo.sha256')));assert(evidenceCsv.includes('matching notices'));
get('sample').click();get('export-history').click();const historyEvidence=downloaded.parts.join('');assert(historyEvidence.includes('exact process history'));assert(!historyEvidence.includes('""tag""'));get('reset').click();
console.log('Notice and history CSV exports identify their source and actual query scopes independently.');

get('reset').click();get('process').value=run('notices[0].ocid');get('process').handlers.input();
const firstNoticeButton=get('notices').children[0].children[2].children[0];
get('process').handlers.change();assert.equal(get('notices').children[0].children[2].children[0],firstNoticeButton);
firstNoticeButton.click();assert(!get('shortlist-add').disabled);get('reset').click();
console.log('Duplicate filter blur/change preserves notice button identity and its first click.');

get("reset").click()
get("shortlist-clear").click()
const toggles = () => get("process-summary").children.map(row => row.children[4].children[0])
const firstToggle = toggles()[0]
for (const button of toggles()) button.click()
assert.equal(firstToggle, toggles()[0])
assert.equal(get("shortlist").children.length, 20)
assert.equal(firstToggle.textContent, "Remove")
get("process-next").click()
assert(toggles().every(btn => btn.disabled))
get("shortlist").children[0].children[4].children[0].click()
assert(toggles().every(btn => !btn.disabled))
toggles()[0].click()
assert.equal(run("processPage"), 1)
assert.equal(get("process").value, "")
get("shortlist-clear").click()
assert(toggles().every(btn => btn.textContent === "Add" && !btn.disabled))
get("reset").click()
console.log("Process shortlist actions preserve paging and respect capacity across pages.")

toggles()[0].click()
toggles()[1].click()
get("save-shortlist").click()
const savedList = JSON.parse(downloaded.parts.join(""))
assert.deepEqual(Object.keys(savedList).sort(), ["process_ids","sample_sha256","schema_version"])
get("shortlist-clear").click()
toggles()[1].click()
get("notice").value = "no-matching-release"
get("notice").handlers.input()
const merge = run("mergeShortlist")
assert.equal(merge(savedList), 1)
assert.equal(merge(savedList), 0)
assert(get("shortlist").children.every(row => row.children[1].textContent === 0))
const priorIds = () => Array.from(run("[...shortlistedProcesses]"))
assert.deepEqual(priorIds(), savedList.process_ids.slice().reverse())
const others = Array.from(run("[...new Set(notices.map(r => r.ocid))]")).filter(id => !priorIds().includes(id))
for (const change of [{sample_sha256:"different"}, {schema_version:2}, {process_ids:[]},
                      {process_ids:[others[0],"unknown"]}, {process_ids:others.slice(0,19)}]) {
  assert.throws(() => merge({...savedList, ...change}))
  assert.deepEqual(priorIds(), savedList.process_ids.slice().reverse())
}
get("shortlist-clear").click()
get("reset").click()
assert.ok(get("save-shortlist").disabled)
console.log("Shortlist files merge atomically against the current sample and filters.")

for (const button of toggles()) button.click()
const selectedRows = () => get("shortlist-notices").children.map(row => row.children.map(td => td.children[0]?.textContent ?? td.textContent))
assert(selectedRows().length > 25)
get("sort").value = "latest"
run("update()")
const beforeCutoff = selectedRows()
assert(beforeCutoff.every((r,i) => !i || beforeCutoff[i-1][0]>=r[0]))
get("scope").value = "cutoff"
run("update()")
assert.equal(selectedRows().length, 0)
assert(get("export-shortlist-notices").disabled)
const boundaryTime = beforeCutoff.at(-1)[0]
get("asof").value = boundaryTime.slice(0,-1)
run("update()")
assert.deepEqual(selectedRows(), beforeCutoff.filter(r => r[0] === boundaryTime))
get("export-shortlist-notices").click()
const shortlistCsv = downloaded.parts.join("")
assert(shortlistCsv.includes("matching shortlisted notices") && shortlistCsv.includes("matching_process_ids"))
assert(shortlistCsv.includes(run("sourceInfo.sha256")))
assert.equal(shortlistCsv.split("\r\n").length, selectedRows().length + 2)
assert(!shortlistCsv.includes(beforeCutoff[0][2]))
get("published-after").value = get("asof").value
run("update()")
assert.equal(selectedRows().length, 0)
get("reset").click()
get("release-view").value = "latest"
run("update()")
assert.equal(selectedRows().length, 20)
get("shortlist-clear").click()
assert.equal(selectedRows().length, 0)
get("reset").click()
console.log("Shortlisted release exports respect current sorting, latest-only mode and both UTC boundaries.")

{
  toggles()[0].click()
  const before = location.hash
  const cells = get("shortlist-notices").children.at(-1).children
  cells[2].children[0].click()
  const item = JSON.parse(get("notice-json").textContent)
  assert.equal(item.id, cells[2].children[0].textContent)
  assert.equal(item.ocid, cells[1].textContent)
  assert(get("notice-inspector").focused)
  get("back-to-shortlist").click()
  assert(get("shortlist-release-count").focused)
  assert.equal(location.hash, before)
  get("shortlist-clear").click()
  assert(get("back-to-shortlist").hidden)
  get("inspection-clear").click()
}

{
  for (const button of toggles().slice(0, 3)) button.click()
  const [a,b,c] = priorIds()
  const sample = [{ocid:a,tag:["award","award","contract"]}, {ocid:a,tag:["award"]}, {ocid:b,tag:["contract"]}]
  run("drawTagMatrix(" + JSON.stringify(sample) + ")")
  const cells = get("tag-counts").children
  assert.deepEqual(cells.map(row => row.children.slice(1).map(td => td.children[0].textContent)),
    [["2","1"],["0","1"],["0","0"]])
  assert.equal(cells[2].children[0].textContent,c)
  assert.equal(cells[0].children[2].children[1].children[0].style.width,"50%")
  get("scope").value = "cutoff"
  run("update()")
  assert(get("shortlist-comparison").hidden)
  assert.equal(get("tag-columns").children[0].children.length,1)
  get("reset").click()
  assert(!get("shortlist-comparison").hidden)
  get("shortlist-clear").click()
}

{
  const undo = get("undo-shortlist")
  toggles()[0].click()
  const one = priorIds()
  assert.equal(merge(savedList), 1)
  assert.equal(merge(savedList), 0)
  assert.throws(() => merge({...savedList, sample_sha256: "other"}))
  undo.click()
  assert.deepEqual(priorIds(), one)
  assert(undo.disabled)
  toggles()[1].click()
  const both = priorIds()
  get("shortlist").children[0].children[4].children[0].click()
  undo.click()
  assert.deepEqual(priorIds(), both)
  get("shortlist-clear").click()
  get("scope").value = "cutoff"
  run("update()")
  undo.click()
  assert.deepEqual(priorIds(), both)
  assert.equal(get("scope").value, "cutoff")
  assert.equal(selectedRows().length, 0)
  assert(get("export-shortlist-notices").disabled)
  assert(undo.disabled)
  get("reset").click()
  assert(selectedRows().length > 0)
  get("shortlist-clear").click()
  run("inspectNotice(visibleNotices[0])")
  get("shortlist-add").click()
  assert(get("shortlist-add").disabled)
  undo.click()
  assert(!get("shortlist-add").disabled)
  assert.deepEqual(priorIds(), [])
  get("inspection-clear").click()
}
console.log("Shortlist undo restores order and respects current filters after clears, removals, additions and merges.")

{
  const add = get("shortlist-page")
  toggles()[1].click()
  const original = priorIds()
  add.click()
  assert.equal(priorIds().length,20)
  assert.equal(priorIds()[0],original[0])
  assert(add.disabled)
  get("undo-shortlist").click()
  assert.deepEqual(priorIds(),original)
  get("process-next").click()
  assert(add.disabled)
  add.click()
  assert.deepEqual(priorIds(),original)
  get("process-last").click()
  assert(!add.disabled)
  add.click()
  assert.equal(priorIds().length,1+toggles().length)
  get("shortlist-clear").click()
  get("reset").click()
}

{
  get("shortlist-page").click()
  const days = () => get("activity-days").children
  const total = () => days().reduce((sum,row)=>sum+Number(row.children[2].textContent),0)
  assert.equal(total(),selectedRows().length)
  get("activity-unit").value = "processes"
  get("activity-unit").handlers.change()
  assert.equal(total(),new Set(selectedRows().map(r=>r[0].slice(0,10)+r[1])).size)
  const day = days()[0].children[0].textContent
  days()[0].children[0].click()
  assert.equal(get("from").value,day)
  assert.equal(get("to").value,day)
  assert(selectedRows().every(r=>r[0].startsWith(day)))
  get("scope").value = "cutoff"
  run("update()")
  assert.equal(days().length,0)
  assert(get("shortlist-activity").hidden)
  get("reset").click()
  get("shortlist-clear").click()
}

{
  const releases = [
    {ocid:"a",id:"3",time:"2025-01-02T01:00:00Z",tag:["award"]},
    {ocid:"b",id:"2",time:"2025-01-02T00:30:00Z",tag:["award"]},
    {ocid:"a",id:"1",time:"2025-01-02T00:00:00Z",tag:["tender"]},
    {ocid:"a",id:"4",time:"2025-01-02T01:00:00Z",tag:["contract","award"]}
  ]
  const updates = run("shortlistUpdates")(releases)
  assert.equal(updates.length,2)
  assert.equal(updates[0].hours,1)
  assert.equal(updates[0].removed.join(),"tender")
  assert.equal(updates[1].added.join(),"contract")
  assert.equal(updates[1].hours,0)
  assert.equal(updates[1].previous.id,"3")
  assert.equal(releases[0].id,"3")
  get("shortlist-page").click()
  const count = get("update-pairs").children.length
  assert.equal(count,selectedRows().length-priorIds().length)
  get("save-updates").click()
  const csv = downloaded.parts.join("")
  assert(csv.includes(run("sourceInfo.sha256")))
  assert.equal(csv.split("\r\n").length,count+2)
  get("release-view").value="latest"
  run("update()")
  assert(get("save-updates").disabled)
  assert.equal(get("update-pairs").children.length,0)
  get("reset").click()
  get("shortlist-clear").click()
}

{
  const filter = get("change-kind")
  const sample = [{added:["a"],removed:[]},{added:[],removed:["a"]},{added:["b"],removed:["a"]},{added:[],removed:[]}]
  for (const [kind,n] of [["changed",3],["added",2],["removed",2],["same",1]]) {
    filter.value = kind
    assert.equal(run("filterUpdates")(sample).length,n)
  }
  get("shortlist-page").click()
  const before = location.hash
  filter.handlers.change()
  const n = get("update-pairs").children.length
  if(n) {
    get("save-updates").click()
    const csv = downloaded.parts.join("")
    assert.equal(csv.split("\r\n").length,n+2)
    assert(csv.includes('"same"'))
  }
  assert.equal(location.hash,before)
  filter.value=""
  filter.handlers.change()
  get("shortlist-clear").click()
}

{
  get("shortlist-page").click()
  const firstPair = run("shortlistUpdates(shortlistedNotices())[0]")
  const button = get("update-pairs").children[0].children[0].children[0]
  button.click()
  const cards = get("pair-cards")
  assert(cards.focused)
  assert.equal(cards.children[0].children[2].textContent,firstPair.previous.time)
  assert.equal(cards.children[1].children[3].textContent,"Tags: "+firstPair.current.tag.join(", "))
  cards.children[2].click()
  assert(button.focused)
  button.click()
  get("scope").value="cutoff"
  run("update()")
  assert(cards.hidden)
  assert.equal(cards.children.length,0)
  get("reset").click()
  get("shortlist-clear").click()
}

{
  get("shortlist-page").click()
  const [processId] = priorIds()
  get("process").value = processId
  get("process-match").value = "exact"
  run("update()")
  get("save-tag-matrix").click()
  const csv = downloaded.parts.join("").split("\r\n")
  assert.equal(csv.length,22)
  assert(csv[0].includes("Tag: "))
  assert(csv[1].startsWith('"'+processId+'","'+selectedRows().length+'"'))
  assert(csv[2].startsWith('"'+priorIds()[1]+'","0","0"'))
  assert(csv[2].includes(run("sourceInfo.sha256")))
  get("scope").value="cutoff"
  run("update()")
  assert(get("save-tag-matrix").disabled)
  get("reset").click()
  get("shortlist-clear").click()
}

{
  get("reset").click()
  get("activity").value = "repeat"
  get("sort").value = "latest"
  run("update(); inspectNotice(visibleNotices[0])")
  const matches = run("visibleNotices.filter(r=>r.ocid===visibleNotices[0].ocid)")
  assert(get("inspection-later").disabled)
  get("inspection-earlier").click()
  assert.equal(JSON.parse(get("notice-json").textContent).id, matches[1].id)
  get("inspection-later").click()
  assert.equal(JSON.parse(get("notice-json").textContent).id, matches[0].id)
  get("activity").value = ""
  get("scope").value = "cutoff"
  get("asof").value = matches[1].time.slice(0,19)
  run("update()")
  assert.equal(get("notice-json").textContent, "")
  assert(get("inspection-earlier").disabled && get("inspection-later").disabled)
  get("reset").click()
}

{
  const panel = get("inspection-change")
  run(`showPreviousChange([
    {id:"A", tag:["x","z"], time:"2024-01-01T23:45:00Z"},
    {id:"B", tag:["y","z"], time:"2024-01-02T00:15:00Z"}
  ], 1)`)
  assert.equal(panel.children[0].textContent,"Since previous match A · 0.50 hours")
  assert.equal(panel.children[1].textContent,"Added tags: y · Removed tags: x")
  run("inspectNotice(visibleNotices[0])")
  assert.match(panel.children[0].textContent,/No earlier matching/)
  get("inspection-clear").click()
  assert.equal(panel.children.length,0)
}

{
  get("reset").click()
  get("notices").children[24].children[2].children[0].click()
  assert(get("notice-inspector").focused)
  get("inspection-next").click()
  get("locate-notice").click()
  assert.equal(run("currentPage"),1)
  assert(get("notices").children[0].children[2].children[0].focused)
  get("page-size").value = "100"
  run("update()")
  get("locate-notice").click()
  assert.equal(run("currentPage"),0)
  assert(get("notices").children[25].children[2].children[0].focused)
  get("inspection-clear").click()
  assert(get("locate-notice").disabled)
  get("reset").click()
}

{
  get("reset").click()
  get("activity").value = "repeat"
  run("update(); inspectNotice(visibleNotices[0])")
  const selected = run("visibleNotices[0]")
  get("inspect-cutoff").click()
  assert(get("history-heading").focused)
  assert.equal(get("scope").value,"cutoff")
  assert.equal(get("process-match").value,"exact")
  assert.equal(get("asof").value,selected.time.slice(0,-1))
  assert(run("visibleHistory").every(r=>r.ocid===selected.ocid && r.time<=selected.time))
  assert(run("visibleHistory").some(r=>r.id===selected.id))
  assert.equal(run("visibleNotices.length"),0)
  get("undo-filters").click()
  assert.equal(get("scope").value,"")
  assert.equal(get("process").value,"")
  assert.equal(get("activity").value,"repeat")
  get("reset").click()
}

{
  get("reset").click()
  get("process-next").click()
  const before = run("visibleNotices")
  for (const order of ["span","recent"]) {
    get("process-order").value = order
    get("process-order").handlers.change()
    assert.equal(run("processPage"),0)
    const rows = run("visibleProcesses")
    const metric = r => Date.parse(r.last) - (order==="span" ? Date.parse(r.first) : 0)
    assert(rows.every((r,i)=>!i || metric(r)<=metric(rows[i-1])))
    assert.equal(run("visibleNotices"), before)
    get("export-processes").click()
    assert(downloaded.parts.join("").split("\r\n")[1].startsWith('"'+rows[0].ocid+'"'))
    get("shortlist-page").click()
    assert.deepEqual(priorIds(), Array.from(rows.slice(0,20),r=>r.ocid))
    get("shortlist-clear").click()
  }
  get("reset").click()
  assert.equal(get("process-order").value,"")
}

{
  get("reset").click()
  const top = get("gap-list").children
  assert.equal(top.length,10)
  assert.match(get("gap-status").textContent,/10 of 89 /)
  const hours = top.map(tr => Number(tr.children[3].textContent))
  assert(hours.every((v,i)=>!i || hours[i-1]>=v))
  const cells = top[0].children
  cells[4].children[0].click()
  const selected = JSON.parse(get("notice-json").textContent)
  assert.equal(selected.ocid,cells[0].textContent)
  assert.equal(selected.id,cells[4].children[0].textContent)
  assert(get("inspection-change").children[0].textContent.includes(hours[0].toFixed(2)))
  get("asof").value = cells[1].textContent.slice(0,-1)
  get("scope").value = "cutoff"
  run("update()")
  assert(get("gap-list").children.every(row=>row.children[2].textContent <= cells[1].textContent))
  get("release-view").value = "latest"
  run("update()")
  assert.equal(get("gap-list").children.length,0)
  get("reset").click()
}

{
  get('reset').click()
  get("save-gaps").click()
  const csv = downloaded.parts.join("").trim().split("\r\n")
  assert.equal(csv.length,90)
  assert(csv[1].includes(get("gap-list").children[0].children[0].textContent))
  assert(csv[89].includes(run("sourceInfo.sha256")))
  get("release-view").value = "latest"
  run("update()")
  assert(get("save-gaps").disabled)
  get('reset').click()
}

{
  get('reset').click()
  const bars = get("gap-chart").children
  assert.deepEqual(Array.from(bars,r=>Number(r.children[2].textContent)),[46,15,15,7,6])
  assert.equal(run("band(0.9999)"),"Under 1 h")
  assert.equal(run("band(1)"),"1 to <6 h")
  bars[4].children[0].click()
  assert.equal(get("gap-list").children.length,6)
  get("save-gaps").click()
  assert.equal(downloaded.parts.join("").trim().split("\r\n").length,7)
  get("clear-duration").click()
  assert.match(get("gap-status").textContent,/10 of 89/)
  get('reset').click()
}

{
  get('reset').click()
  const key = JSON.stringify([["tender"],["tenderUpdate"]])
  get("tag-pair").value = key
  get("tag-pair").handlers.change()
  assert.match(get("gap-status").textContent,/10 of 17 /)
  assert.equal(run("matchingGaps(visibleNotices).every(p=>p.previous.tag[0]==='tender' && p.current.tag[0]==='tenderUpdate')"),true)
  get("save-gaps").click()
  assert.equal(downloaded.parts.join("").trim().split("\r\n").length,18)
  get("release-view").value="latest"
  run("update()")
  assert.equal(get("tag-pair").value,"")
  assert(get("tag-pair").disabled)
  get('reset').click()
}
