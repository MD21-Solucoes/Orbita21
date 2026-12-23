document.querySelectorAll('[data-ncm-mask]').forEach(field=>{
 const mask=()=>{
  const caret=field.selectionStart??field.value.length;
  const digitsBefore=field.value.slice(0,caret).replace(/\D/g,'').length;
  const digits=field.value.replace(/\D/g,'').slice(0,8);
  field.value=[digits.slice(0,4),digits.slice(4,6),digits.slice(6,8)].filter(Boolean).join('.');
  if(document.activeElement===field){
   let position=0,count=0;
   while(position<field.value.length&&count<digitsBefore){if(/\d/.test(field.value[position]))count++;position++;}
   if(field.value[position]==='.')position++;
   field.setSelectionRange(position,position);
  }
 };
 if(/^[0-9.]*$/.test(field.value)&&field.value.replace(/\D/g,'').length<=8)mask();
 field.addEventListener('input',mask);
 field.addEventListener('blur',()=>{if(/^[0-9.]*$/.test(field.value))mask();});
});
