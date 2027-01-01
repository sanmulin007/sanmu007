(function(){
  var input=document.getElementById('search-input');
  var box=document.getElementById('search-results');
  if(!input||!box)return;
  var indexUrl=input.getAttribute('data-index')||'search-index.json';
  var prefix=input.getAttribute('data-prefix')||'';
  var index=null;
  function esc(s){return s.replace(/[&<>"']/g,function(c){return{'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c];});}
  function render(list,q){
    if(!q){box.innerHTML='';return;}
    if(!list.length){box.innerHTML='<p>找不到符合「'+esc(q)+'」的文章。</p>';return;}
    var h='<p>搜尋結果：</p><ul class="posts">';
    list.slice(0,50).forEach(function(a){
      h+='<li data-date="'+esc(a.date)+'"><a href="'+esc(prefix+a.url)+'">'+esc(a.title)+'</a><span class="meta">'+esc(a.date)+'｜'+esc(a.category)+'</span></li>';
    });
    box.innerHTML=h+'</ul>';
    if(window.__markNew)window.__markNew(box);
  }
  input.addEventListener('input',function(){
    var q=input.value.trim().toLowerCase();
    if(!q){render([],q);return;}
    function run(){
      var hits=index.filter(function(a){
        return (a.title+' '+a.category+' '+(a.tags||[]).join(' ')+' '+a.summary).toLowerCase().indexOf(q)!==-1;
      });
      render(hits,q);
    }
    if(index){run();return;}
    fetch(indexUrl).then(function(r){return r.json();}).then(function(d){index=d;run();})
      .catch(function(){box.innerHTML='<p>搜尋索引載入失敗，請改用分類瀏覽。</p>';});
  });
})();
