const {chromium}=require('playwright');
(async()=>{const b=await chromium.launch();const p=await b.newPage({viewport:{width:1280,height:720}});
await p.goto('file://'+process.argv[2]);await p.evaluate(()=>document.fonts.ready);await p.waitForTimeout(500);
await p.pdf({path:process.argv[3],width:'1280px',height:'720px',printBackground:true});
const n=await p.locator('.slide').count();
for(let i=0;i<n;i++){await p.locator('.slide').nth(i).screenshot({path:`shots/s${i+1}.png`});
 const o=await p.locator('.slide').nth(i).evaluate(e=>{const f=e.querySelector('.foot').getBoundingClientRect().top;let m=0;e.querySelectorAll('.cols *').forEach(x=>{m=Math.max(m,x.getBoundingClientRect().bottom)});return m>f-2});if(o)console.log('TOO TALL slide',i+1);}
await b.close();})();
