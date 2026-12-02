document.querySelectorAll('.alert').forEach(el=>{setTimeout(()=>{el.style.opacity='0';setTimeout(()=>el.remove(),400)},4500)});
document.querySelectorAll('.product').forEach(card=>{card.addEventListener('click',()=>{card.classList.add('tap');setTimeout(()=>card.classList.remove('tap'),220)})});
