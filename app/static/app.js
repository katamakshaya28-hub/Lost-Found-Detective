const statusBox=document.querySelector('#status');
const firebaseConfig={apiKey:document.body.dataset.firebaseApiKey,authDomain:document.body.dataset.firebaseAuthDomain,projectId:document.body.dataset.firebaseProjectId,appId:document.body.dataset.firebaseAppId};
let firebaseAuth;
const signIn=document.querySelector('#sign-in'),signOut=document.querySelector('#sign-out');
if(signIn&&firebaseConfig.apiKey){
 signIn.addEventListener('click',async()=>{try{const {initializeApp}=await import('https://www.gstatic.com/firebasejs/11.6.1/firebase-app.js');const {getAuth,GoogleAuthProvider,signInWithPopup}=await import('https://www.gstatic.com/firebasejs/11.6.1/firebase-auth.js');firebaseAuth=getAuth(initializeApp(firebaseConfig));await signInWithPopup(firebaseAuth,new GoogleAuthProvider());statusBox.textContent='Signed in with Google.';signIn.hidden=true;signOut.hidden=false;loadDashboard();}catch{statusBox.textContent='Sign in could not be completed. Check Firebase settings.';}});
 signOut.addEventListener('click',async()=>{if(firebaseAuth)await firebaseAuth.signOut();localStorage.removeItem('idToken');signIn.hidden=false;signOut.hidden=true;statusBox.textContent='Signed out.';});
}
async function loadDashboard(){if(firebaseAuth?.currentUser){localStorage.setItem('idToken',await firebaseAuth.currentUser.getIdToken());}loadList('items','/api/items',x=>`${x.kind}: ${x.description} · ${x.status}`);loadList('matches','/api/matches',x=>`Possible match · ${Math.round(x.score*100)}%`);loadList('notifications','/api/notifications',x=>`${x.title}: ${x.message}`);}
const mapsKey=document.body.dataset.mapsKey;
if(mapsKey){
 const script=document.createElement('script');script.src=`https://maps.googleapis.com/maps/api/js?key=${encodeURIComponent(mapsKey)}&libraries=places&loading=async`;script.async=true;
 script.onload=()=>{const mapEl=document.querySelector('#map');if(!mapEl||!window.google?.maps)return;const map=new google.maps.Map(mapEl,{center:{lat:37.7749,lng:-122.4194},zoom:12});const marker=new google.maps.Marker({map,draggable:true});const lat=document.querySelector('#latitude'),lng=document.querySelector('#longitude');const place=document.querySelector('#location_name');const set=(p)=>{lat.value=p.lat();lng.value=p.lng();marker.setPosition(p);map.panTo(p);};map.addListener('click',e=>set(e.latLng));marker.addListener('dragend',e=>set(e.latLng));if(google.maps.places?.Autocomplete){const autocomplete=new google.maps.places.Autocomplete(place,{fields:['geometry','formatted_address','name']});autocomplete.addListener('place_changed',()=>{const p=autocomplete.getPlace();if(p.geometry?.location){place.value=p.formatted_address||p.name||place.value;set(p.geometry.location);}});}};
 document.head.append(script);
}
const form=document.querySelector('#report-form');
if(form){
 const kindInputs=form.querySelectorAll('input[name="kind"]');
 const hidden=form.querySelector('#hidden_detail');
 const sync=()=>{const show=form.querySelector('input[name="kind"]:checked').value==='found';hidden.hidden=!show;form.querySelector('#hidden-label').hidden=!show;form.querySelector('#private-help').hidden=!show;hidden.required=show;};
 kindInputs.forEach(x=>x.addEventListener('change',sync));sync();
 form.addEventListener('submit',async e=>{e.preventDefault();statusBox.textContent='Submitting report and looking for matches…';try{const token=firebaseAuth?.currentUser?await firebaseAuth.currentUser.getIdToken():localStorage.getItem('idToken');const response=await fetch('/api/items',{method:'POST',body:new FormData(form),headers:token?{Authorization:`Bearer ${token}`}:{}});const data=await response.json();if(!response.ok)throw new Error(data.detail||'Could not submit report.');statusBox.textContent='Report received. Matching has started.';form.reset();sync();}catch(err){statusBox.textContent=err.message;}});
}
async function loadList(id,url,render){const el=document.getElementById(id);if(!el)return;try{const token=localStorage.getItem('idToken');const r=await fetch(url,{headers:token?{Authorization:`Bearer ${token}`}:{}});if(!r.ok)throw new Error('Sign in required');const data=await r.json();el.replaceChildren();data.forEach(x=>{const p=document.createElement('p');p.textContent=render(x);el.append(p);});if(!data.length)el.textContent='Nothing here yet.';}catch{el.textContent='Sign in to view this section.';}}
if(document.getElementById('items'))loadDashboard();
