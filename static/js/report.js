(()=>{const form=document.getElementById('report-form');if(!form)return;
let timer=null,dirty=false,saving=false,pending=false;
const status=document.getElementById('save-status'),btn=document.getElementById('save-button');
async function save(){clearTimeout(timer);if(saving){pending=true;return;}if(!dirty)return;
saving=true;dirty=false;btn.disabled=true;status.textContent='Menyimpan...';
try{const res=await fetch(form.action||location.href,{method:'POST',body:new FormData(form),headers:{'X-Requested-With':'XMLHttpRequest'}});
const data=await res.json();if(!res.ok||!data.ok)throw new Error(data.error||'Gagal menyimpan.');
form.elements.revision.value=data.revision;
document.getElementById('completion').textContent=data.done+' / '+data.total+' isian';
document.getElementById('completion-bar').style.width=(data.done/data.total*100)+'%';
document.getElementById('ready').textContent=data.ready?'Lengkap':'Belum lengkap';
document.getElementById('validation').textContent=data.ready?'':'Lengkapi isian dan biodata wajib.';
status.textContent='Tersimpan: '+data.updated.replace('T',' ');
}catch(e){dirty=true;status.textContent=e.message+' — perubahan belum tersimpan.';pending=false;}
finally{saving=false;btn.disabled=false;if(pending){pending=false;save();}}
}
function changed(){dirty=true;status.textContent='Perubahan belum tersimpan';clearTimeout(timer);timer=setTimeout(save,1200);}
form.addEventListener('input',changed);form.addEventListener('change',changed);
form.addEventListener('submit',e=>{e.preventDefault();dirty=true;save();});
window.addEventListener('beforeunload',e=>{if(dirty||saving){e.preventDefault();e.returnValue='';}});
form.addEventListener('keydown',e=>{if((e.ctrlKey||e.metaKey)&&e.key.toLowerCase()==='s'){e.preventDefault();dirty=true;save();}if(e.target.classList.contains('grade-select')&&['1','2','3','4','5'].includes(e.key)){const v=['BSB','BSH','MB','BB','BD'][Number(e.key)-1];if([...e.target.options].some(o=>o.value===v)){e.preventDefault();e.target.value=v;changed();}}});
})();