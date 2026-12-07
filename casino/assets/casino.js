(() => {
  const $ = id => document.getElementById(id);
  const order = [0,32,15,19,4,21,2,25,17,34,6,27,13,36,11,30,8,23,10,5,24,16,33,1,20,14,31,9,22,18,29,7,28,12,35,3,26];
  const reds = new Set([1,3,5,7,9,12,14,16,18,19,21,23,25,27,30,32,34,36]);
  const labels = {red:'Красное',black:'Чёрное',even:'Чётное',odd:'Нечётное',number:'Число'};
  const color = n => n === 0 ? 'green' : reds.has(n) ? 'red' : 'black';
  const step = 360 / 37;
  $('wheel').style.background = `conic-gradient(from ${-step/2}deg,${order.map((n,i)=>`${n===0?'#306c43':reds.has(n)?'#8b353b':'#15211b'} ${i*step}deg ${(i+1)*step}deg`).join(',')})`;
  order.forEach((number,index) => {const el=document.createElement('span');el.textContent=number;el.style.transform=`translate(-50%,-50%) rotate(${index*step}deg) translateY(calc(var(--diameter) * -.405))`;$('numbers').append(el);});
  let csrf='', kind='red', busy=false, rotation=0, pending=null, animations=[], currentBalance=0, allIn=false;
  const amount = n => n.toLocaleString('ru-RU');
  const error = text => {$('error').textContent=text;};
  function lock(value) {
    busy=value;
    document.querySelectorAll('#bets button,.chips button,#stake,#number,#reset,#spin,#pawn-items button').forEach(el=>el.disabled=value||!!pending&&el.id!=='spin'||el.dataset.unaffordable==='true');
  }
  function render(data) {
    csrf=data.csrf;
    $('guest').hidden=true;$('game').hidden=false;$('logout').hidden=false;
    $('welcome').textContent=`Привет, ${data.user.name}. Стипендия — 2600. Цель — Ламборгини.`;
    currentBalance=data.balance;
    $('stake').max=currentBalance;
    if(allIn)$('stake').value=currentBalance;
    $('balance').textContent=amount(data.balance);
    $('goal-value').textContent=`${amount(data.balance)} / ${amount(data.goal)}`;
    $('goal-bar').style.width=`${Math.min(100,data.balance/data.goal*100)}%`;
    $('goal-message').textContent=data.balance>=data.goal?'На Ламборгини накоплено.':`Осталось ${amount(data.goal-data.balance)}.`;
    document.querySelector('.food-goal').classList.toggle('goal-complete',data.balance>=data.goal);
    $('pawn-items').replaceChildren();
    data.pawn.forEach(item=>{
      const card=document.createElement('article');card.className='pawn-card'+(item.sold?' pawn-sold':'');
      const title=document.createElement('h3');title.textContent=item.title;
      const button=document.createElement('button');button.textContent=item.sold?`Выкупить · ${amount(item.amount)}`:`+${amount(item.amount)} фишек`;button.dataset.unaffordable=String(item.sold&&currentBalance<item.amount);button.disabled=busy||!!pending||button.dataset.unaffordable==='true';
      if(button.dataset.unaffordable==='true')button.title='Не хватает фишек на выкуп';
      button.addEventListener('click',()=>pawn(item.id,item.sold));card.append(title,button);$('pawn-items').append(card);
    });
    $('history').replaceChildren();$('last-numbers').replaceChildren();
    data.history.forEach((item,index)=>{
      const row=document.createElement('div');row.className='history-row';
      const number=document.createElement('span');number.className='history-number';number.style.color=item.color==='red'?'#eb9297':item.color==='green'?'#b6ed87':'#d5e0d6';number.textContent=item.number;
      const bet=document.createElement('span');bet.textContent=`${labels[item.kind]}${item.kind==='number'?' '+item.selected:''} · ${amount(item.stake)} фишек`;
      const profit=document.createElement('span');profit.className=item.profit>0?'positive':'';profit.textContent=(item.profit>0?'+':'')+amount(item.profit);
      row.append(number,bet,profit);$('history').append(row);
      if(index<8){const badge=document.createElement('span');badge.className=item.color;badge.textContent=item.number;$('last-numbers').append(badge);}
    });
    renderRanking(data.leaderboard);
    updateStake();
    if(!data.history.length){const p=document.createElement('p');p.className='empty';p.textContent='Здесь появится твоя первая игра.';$('history').append(p);}
  }
  function renderRanking(data) {
    $('ranking').replaceChildren();
    $('my-rank').textContent=`Твоё место: ${data.mine.place} из ${data.total}`;
    const addRow=player=>{
      const row=document.createElement('div');row.className='ranking-row'+(player.me?' ranking-me':'');
      const place=document.createElement('span');place.className='ranking-place';place.textContent=String(player.place).padStart(2,'0');
      const name=document.createElement('span');name.className='ranking-name';name.textContent=player.name+(player.me?' · ты':'');
      if(player.character){const badge=document.createElement('small');badge.className='character-badge';badge.textContent='NPC';name.append(badge);}
      const balance=document.createElement('strong');balance.textContent=amount(player.balance);
      row.append(place,name,balance);$('ranking').append(row);
    };
    data.players.forEach(addRow);
    if(!data.players.some(player=>player.me)){
      const divider=document.createElement('div');divider.className='ranking-divider';divider.textContent='···';$('ranking').append(divider);addRow(data.mine);
    }
  }
  $('refresh-ranking').addEventListener('click',async()=>{
    const button=$('refresh-ranking');button.disabled=true;$('ranking-error').textContent='';
    try{
      const response=await fetch('/api/casino/leaderboard',{cache:'no-store'});
      if(!response.ok)throw Error('Не удалось обновить рейтинг.');
      renderRanking(await response.json());
    }catch(caught){$('ranking-error').textContent=caught.message;}
    finally{button.disabled=false;}
  });
  async function load() {
    const response=await fetch('/api/casino',{cache:'no-store'});
    if(response.status===401){$('guest').hidden=false;$('game').hidden=true;$('logout').hidden=true;return;}
    if(!response.ok)throw Error('Не удалось загрузить баланс. Обнови страницу.');
    render(await response.json());
  }
  document.querySelectorAll('#bets button').forEach(button=>button.addEventListener('click',()=>{
    if(busy||pending)return;
    kind=button.dataset.kind;
    document.querySelectorAll('#bets button').forEach(el=>{el.classList.toggle('selected',el===button);el.setAttribute('aria-pressed',el===button?'true':'false');});
    $('number-label').hidden=kind!=='number';
  }));
  function updateStake(){document.querySelectorAll('.chips button').forEach(el=>el.classList.toggle('active',el.dataset.stake==='all'?allIn:!allIn&&Number(el.dataset.stake)===Number($('stake').value)));$('spin').textContent=`Крутить · ${$('stake').value||'0'}`;}
  $('stake').addEventListener('input',()=>{allIn=false;updateStake();});
  document.querySelectorAll('.chips button').forEach(button=>button.addEventListener('click',()=>{allIn=button.dataset.stake==='all';$('stake').value=allIn?currentBalance:button.dataset.stake;updateStake();}));
  $('skip').addEventListener('click',()=>animations.forEach(animation=>animation.finish()));
  $('spin').addEventListener('click',async()=>{
    if(busy)return;
    error('');
    const stake=Number($('stake').value), number=Number($('number').value);
    if(!pending && (!Number.isSafeInteger(stake)||stake<1||stake>currentBalance||(kind==='number'&&(!Number.isInteger(number)||number<0||number>36)))){error('Ставка должна быть целой, от 1 до текущего баланса. Для ставки на число выбери 0–36.');return;}
    pending??={stake,kind,number:kind==='number'?number:null,request_id:crypto.randomUUID()};
    lock(true);$('outcome').textContent='Ставка отправлена…';$('outcome').className='outcome';
    try{
      const response=await fetch('/api/casino/spin',{method:'POST',headers:{'Content-Type':'application/json','X-CSRF-Token':csrf},body:JSON.stringify(pending)});
      const data=await response.json().catch(()=>({}));
      if(!response.ok){pending=null;throw Error(data.error==='insufficient_balance'?'Не хватает фишек для этой ставки.':response.status===401?'Сессия закончилась. Обнови страницу и войди снова.':'Ставка отклонена. Обнови страницу и попробуй снова.');}
      $('outcome').textContent='Колесо вращается…';
      const target=(360-order.indexOf(data.number)*step)%360;
      const next=rotation+360*5+(target-rotation%360+360)%360;
      const duration=matchMedia('(prefers-reduced-motion: reduce)').matches?120:4400;
      animations=[$('wheel').animate([{transform:`rotate(${rotation}deg)`},{transform:`rotate(${next}deg)`}],{duration,easing:'cubic-bezier(.12,.65,.15,1)',fill:'forwards'}),$('ball-orbit').animate([{transform:'rotate(0deg)'},{transform:'rotate(-2160deg)'}],{duration,easing:'cubic-bezier(.1,.6,.15,1)',fill:'forwards'})];
      $('skip').hidden=duration<1000;
      await Promise.all(animations.map(animation=>animation.finished));
      $('wheel').style.transform=`rotate(${next}deg)`;animations.forEach(animation=>animation.cancel());animations=[];rotation=next;
      pending=null;
      $('outcome').textContent=`${data.number} · ${data.color==='red'?'красное':data.color==='black'?'чёрное':'зеро'}. ${data.profit>0?'Выигрыш: +'+amount(data.profit):'Результат: '+amount(data.profit)} фишек.`;
      $('outcome').classList.toggle('win',data.profit>0);
      await load();
    }catch(caught){error(caught.message||'Нет связи с сервером. Повтори запрос.');$('outcome').textContent=pending?'Ответ не получен. Повтор безопасен: ставка не спишется дважды.':'Выбери другую ставку.';}
    finally{
      lock(false);$('skip').hidden=true;
      if(pending){document.querySelectorAll('#bets button,.chips button,#stake,#number,#reset').forEach(el=>el.disabled=true);$('spin').textContent='Повторить запрос';}
      else updateStake();
    }
  });
  async function pawn(item, redeem=false) {
    if(busy||pending)return;
    lock(true);error('');
    try{
      const response=await fetch(redeem?'/api/casino/redeem':'/api/casino/pawn',{method:'POST',headers:{'Content-Type':'application/json','X-CSRF-Token':csrf},body:JSON.stringify({item})});
      const data=await response.json().catch(()=>({}));
      if(!response.ok)throw Error(data.error==='insufficient_balance'?'Не хватает фишек на выкуп.':data.error==='not_pledged'?'Эта вещь уже у тебя.':data.error==='already_sold'?'Эту вещь уже сдали.':'Сделка не прошла. Обнови страницу.');
      $('pawn-result').textContent=redeem?`Выкуплено. −${amount(data.amount)}.`:`${data.title}: +${amount(data.amount)}.`;
      await load();
    }catch(caught){error(caught.message);}finally{lock(false);}
  }
  $('reset').addEventListener('click',async()=>{if(busy)return;lock(true);error('');try{const response=await fetch('/api/casino/reset',{method:'POST',headers:{'X-CSRF-Token':csrf}});if(!response.ok)throw Error('Не удалось сбросить баланс.');await load();$('outcome').textContent='Начался новый семестр. Стипендия 2600 зачислена.';}catch(caught){error(caught.message);}finally{lock(false);}});
  $('logout').addEventListener('click',async()=>{if(busy||pending){error('Сначала дождись результата ставки.');return;}try{const response=await fetch('/auth/logout',{method:'POST',headers:{'X-CSRF-Token':csrf}});if(!response.ok)throw Error('Не удалось выйти.');location.reload();}catch(caught){error(caught.message);}});
  load().catch(caught=>error(caught.message)).finally(()=>$('loading').hidden=true);
})();
