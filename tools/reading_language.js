/* Reading language of a demonstration page. The active record, source links, file excerpts and saved model output stay as they are. */
(()=>{
'use strict';
const root=document.querySelector('main'),picker=document.getElementById('cb-locale');
if(!root||!picker)return;
const conf=@@TEXTS@@,texts=new Map(conf.texts),memo=new WeakMap(),attrs=new WeakMap(),englishTitle=document.title;
const q=new URL(location.href).searchParams.get('lang');
let zh=q==='zh'||q==='zh-Hant';
if(!q)try{zh=localStorage.getItem('lab-lang')==='zh'}catch{}
function translate(n){
 if(n.nodeType!==3||!n.parentElement||n.parentElement.closest('script,style,pre,code,blockquote,#source,#raw,#rules,#policy-json,#provenance,#prompt,#cb-locale,.source-section'))return;
 const raw=n.data,key=raw.trim();
 if(!key)return;
 const old=memo.get(n);
 let pair=old&&old.includes(raw)?old:null;
 if(!pair){
  const a=texts.get(key);
  if(!a)return;
  // no space between two Chinese texts, or beside a full-width mark
  const left=raw.slice(0,raw.indexOf(key)),right=raw.slice(raw.indexOf(key)+key.length);
  const near=(s,last)=>{const t=(s&&s.textContent||'').trim(),v=(texts.get(t)||[0,t])[1];return /[\u3400-\u9fff]/.test(last?v.slice(-1):v.charAt(0))};
  const tight=/^[\u3400-\u9fff]/.test(a[1])&&near(n.previousSibling,true),snug=/[\u3400-\u9fff]$/.test(a[1])&&near(n.nextSibling,false);
  pair=[left+a[0]+right,(tight||/^[，。；：、）」』！？]/.test(a[1])?'':left)+a[1]+(snug||/[，。；：、（「『！？]$/.test(a[1])?'':right)];
  memo.set(n,pair);
 }
 const next=pair[+zh];
 if(next!==raw)n.data=next;
}
function labels(e){
 if(!e.closest||e.closest('#cb-locale'))return;
 for(const key of ['aria-label','data-label']){
  if(!e.hasAttribute(key))continue;
  const seen=attrs.get(e)||{},v=e.getAttribute(key),a=seen[key]&&seen[key].includes(v)?seen[key]:texts.get(v);
  if(!a)continue;
  seen[key]=a;attrs.set(e,seen);
  if(v!==a[+zh])e.setAttribute(key,a[+zh]);
 }
}
function apply(e){
 if(e.nodeType===3){translate(e);return}
 if(e.nodeType!==1||e.closest('pre,code,script,style,noscript,#cb-locale'))return;
 labels(e);e.querySelectorAll('[aria-label],[data-label]').forEach(labels);
 const walker=document.createTreeWalker(e,NodeFilter.SHOW_TEXT);
 let n;
 while((n=walker.nextNode()))translate(n);
}
function display(update){
 const l=zh?'zh':'en';
 root.lang=document.documentElement.lang=zh?'zh-Hant':'en';
 root.setAttribute('data-review-lang',l);
 document.title=zh?conf.title+' | 高英瑋':englishTitle;
 for(const b of picker.querySelectorAll('button'))b.setAttribute('aria-pressed',String(b.dataset.cbChoice===l));
 picker.setAttribute('aria-label',zh?'閱讀語言':'Reading language');
 apply(root);
 for(const g of root.querySelectorAll('h1 .cb-title-group+.cb-title-group')){const s=g.previousSibling;if(s&&s.nodeType===3)s.data=zh?'':' '}
 if(update){
  const u=new URL(location.href);u.searchParams.set('lang',l);
  try{history.replaceState(history.state,'',u.pathname+u.search+u.hash);localStorage.setItem('lab-lang',l)}catch{}
 }
}
picker.addEventListener('click',e=>{const b=e.target.closest('button[data-cb-choice]');if(!b)return;zh=b.dataset.cbChoice==='zh';display(true)});
function start(){
 picker.hidden=false;
 // ?guidance=KA-01 opens that article on the escalation page
 const entry=new URL(location.href).searchParams.get('guidance');
 if(/^KA-0[123]$/.test(entry||'')){
  const open=Array.from(root.querySelectorAll('[data-article]')).find(b=>b.dataset.article===entry);
  if(open)open.click();
 }
 display(false);
 new MutationObserver(rows=>{
  for(const row of rows){
   if(row.type==='characterData')translate(row.target);
   else for(const x of row.addedNodes)apply(x);
  }
 }).observe(root,{subtree:true,childList:true,characterData:true});
}
if(document.readyState==='loading')document.addEventListener('DOMContentLoaded',start,{once:true});else start();
})();
