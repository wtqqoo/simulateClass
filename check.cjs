const vm=require('node:vm'), assert=require('node:assert/strict')
const el=()=>({append(){},children:[],replaceChildren(){},insertAdjacentHTML(){},querySelector:el,addEventListener(){},showModal(){},value:'rule'})
const elements={};const ctx={document:{getElementById:id=>elements[id]??=el(),createElement:el,querySelector:el},window:{},location:{protocol:"file:"},structuredClone,assert}
const src=require('node:fs').readFileSync('index.html','utf8').split('<script>')[1].split('</script>')[0]
vm.runInNewContext(src+`
assert.equal(history.length,1)
selected=0
ask(examples[1]);ask(examples[3]);ask(examples[4]);ask(examples[5])
assert.equal(state.say[0],'它跑不掉！')
assert.equal(state.seen[1],0)
$('undo').onclick()
assert.equal(history.length,4)
ask(examples[6])
assert.ok(state.say[0].includes('搬'))
$('review').onclick()
assert.ok($('summary').textContent.includes('Jack'))
init();ask(examples[3]);assert.equal(state.say[1],'能。')
`,ctx)
