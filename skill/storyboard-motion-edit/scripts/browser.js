// Finds Playwright and a Chromium-type browser wherever this computer keeps them.
const path=require('path'),os=require('os'),cp=require('child_process');
const HOME=process.env.SME_HOME||path.join(os.homedir(),'.cache/storyboard-motion-edit');
function pw(){for(const f of[()=>path.join(HOME,'node_modules/playwright'),()=>'playwright',()=>path.join(cp.execSync('npm root -g',{encoding:'utf8',stdio:['ignore','pipe','ignore']}).trim(),'playwright')])try{return require(f())}catch{}throw Error('Playwright is not installed. Run: run.py setup')}
async function launch(gl){const {chromium}=pw(),args=gl&&process.platform==='linux'?['--use-gl=angle','--use-angle=swiftshader','--enable-unsafe-swiftshader']:[];let last;
 for(const o of[process.env.SME_CHROME&&{executablePath:process.env.SME_CHROME},{},{channel:'chrome'},{channel:'msedge'}].filter(Boolean))try{return await chromium.launch({args,...o})}catch(e){last=e}
 throw Error('No browser could start. If your agent runs commands in a sandbox, allow this command to run outside it. '+String(last&&last.message).split('\n')[0])}
module.exports={launch,HOME};
