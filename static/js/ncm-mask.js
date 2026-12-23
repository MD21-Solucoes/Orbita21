document.querySelectorAll('[data-ncm-mask],[data-cest-mask],[data-cfop-mask]').forEach(field=>{
 const groups=field.hasAttribute('data-cest-mask')?[2,3,2]:field.hasAttribute('data-cfop-mask')?[4]:[4,2,2];
 const length=groups.reduce((sum,value)=>sum+value,0);
 const mask=()=>{
  const caret=field.selectionStart??field.value.length;
  const digitsBefore=field.value.slice(0,caret).replace(/\D/g,'').length;
  const digits=field.value.replace(/\D/g,'').slice(0,length);
  let offset=0;
  field.value=groups.map(size=>{const part=digits.slice(offset,offset+size);offset+=size;return part;}).filter(Boolean).join('.');
  if(document.activeElement===field){
   let position=0,count=0;
   while(position<field.value.length&&count<digitsBefore){if(/\d/.test(field.value[position]))count++;position++;}
   if(field.value[position]==='.')position++;
   field.setSelectionRange(position,position);
  }
 };
 if(/^[0-9.]*$/.test(field.value)&&field.value.replace(/\D/g,'').length<=length)mask();
 field.addEventListener('input',mask);
 field.addEventListener('blur',()=>{if(/^[0-9.]*$/.test(field.value))mask();});
});
