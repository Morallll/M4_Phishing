const el=id=>document.getElementById(id);
const kind=()=>document.querySelector('input[name=kind]:checked').value;
let seq=0;
function resetView(){
  seq++;
  el('mailFields').classList.toggle('hidden',kind()!=='email');
  el('urlFields').classList.toggle('hidden',kind()!=='url');
  el('result').classList.add('hidden');
  el('errorMessage').classList.add('hidden');
  el('checkButton').disabled=false;
  el('checkButton').textContent=kind()==='email'?'Kiểm tra email':'Kiểm tra URL';
}
document.querySelectorAll('input,textarea').forEach(node=>node.addEventListener('input',resetView));
fetch('/api/info').then(r=>r.json()).then(x=>{
  el('info').textContent=x.email+' email · '+x.url+' URL · Mô hình email '+x.model+
    ' ('+x.train+' huấn luyện, '+x.test+' kiểm tra)';
}).catch(()=>el('info').textContent='Chưa đọc được thông tin mô hình.');
async function checkEmail(){
  resetView();
  const current=seq, email=kind()==='email', button=el('checkButton');
  const body=email?{kind:'email',title:el('title').value.trim(),content:el('content').value.trim()}:
    {kind:'url',url:el('url').value.trim()};
  try{
    if(Object.values(body).some(v=>!v))throw Error(email?'Vui lòng nhập đủ tiêu đề và nội dung.':'Vui lòng nhập URL.');
    button.disabled=true;button.textContent='Đang phân tích…';
    const r=await fetch('/api/check',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify(body)});
    const d=await r.json();
    if(current!==seq)return;
    if(!r.ok||!d.success)throw Error(d.message||'Không thể kiểm tra dữ liệu.');
    const risk=d.prediction==='lua_dao', name=email?'Email':'URL';
    el('result').className='result '+(risk?'phishing':'normal');
    el('resultTitle').textContent=name+(risk?' có dấu hiệu lừa đảo':' được phân loại là thông thường');
    el('resultDescription').textContent=risk?'Hãy xác minh nguồn gửi trước khi thực hiện yêu cầu.':'Kết quả dự đoán không bảo đảm an toàn tuyệt đối.';
    el('confidence').textContent='Độ tin cậy của nhãn dự đoán: '+(100*d.confidence).toFixed(2)+'%';
    el('reasonTitle').textContent=risk?'Dấu hiệu và thông tin cần kiểm tra':'Giải thích kết quả';
    el('indicatorList').replaceChildren();
    for(const item of (d.indicators.length?d.indicators:['Chưa có dấu hiệu khớp với bộ quy tắc.']).slice(0,3)){
      const li=document.createElement('li');li.textContent=item;el('indicatorList').appendChild(li);
    }
  }catch(err){
    if(current===seq){el('errorMessage').textContent=err.message;el('errorMessage').classList.remove('hidden');el('errorMessage').focus();}
  }finally{
    if(current===seq){button.disabled=false;button.textContent=email?'Kiểm tra email':'Kiểm tra URL'}
  }
}
