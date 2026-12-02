const articles=JSON.parse(document.getElementById('articles').textContent);
function readArticle(title){
  const item=cards.find(card=>card.title===title);
  if(!item)return;
  details(title,[{title:'进入业务页面 →',href:item.href}]);
  const copy=document.createElement('div');
  copy.className='article-copy';
  let list;
  for(const block of articles[title]||[]){
    if(block.type==='bullet'){
      if(!list){list=document.createElement('ul');copy.append(list)}
      const li=document.createElement('li');li.textContent=block.text;list.append(li);
    }else{
      list=null;
      const p=document.createElement('p');p.textContent=block.text;copy.append(p);
    }
  }
  peek.querySelector('div').prepend(copy);
}
cards.forEach(item=>item.row.onclick=()=>readArticle(item.title));
hero.addEventListener('click',e=>{const link=e.target.closest('[data-article]');if(link)readArticle(link.dataset.article)});
