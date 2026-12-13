(() => {
    const nav=document.querySelector('.market-nav');
    const menu=nav?.querySelector('.menu-switch');
    const links=nav?.querySelector('nav');
    function toggle(open){
        links.classList.toggle('open',open);
        menu.setAttribute('aria-expanded',String(open));
    }
    menu?.addEventListener('click',()=>toggle(!links.classList.contains('open')));
    links?.addEventListener('click',()=>toggle(false));
    nav?.addEventListener('keydown',e=>{if(e.key==='Escape'){toggle(false);menu?.focus();}});
    if(nav){
        const update=()=>nav.classList.toggle('scrolled',window.scrollY>10);
        window.addEventListener('scroll',update,{passive:true});
        update();
    }
    if(links){
        const destinations=[...links.querySelectorAll('a[href^="#"]')];
        const marker=new IntersectionObserver(entries=>{
            for(const entry of entries){
                if(!entry.isIntersecting) continue;
                for(const link of destinations){
                    if(link.hash==='#'+entry.target.id) link.setAttribute('aria-current','location');
                    else link.removeAttribute('aria-current');
                }
            }
        },{rootMargin:'-10% 0px -55% 0px'});
        destinations.forEach(a=>marker.observe(document.querySelector(a.hash)));
    }
    if(!window.gsap || !window.ScrollTrigger) return;
    gsap.registerPlugin(ScrollTrigger);
    const mm=gsap.matchMedia();
    mm.add('(prefers-reduced-motion: no-preference)',()=>{
        const heading=document.querySelector('.hero-copy h1');
        if(heading){
            const walker=document.createTreeWalker(heading,NodeFilter.SHOW_TEXT);
            const texts=[];
            while(walker.nextNode()) texts.push(walker.currentNode);
            heading.setAttribute('aria-label',heading.textContent);
            for(const node of texts){
                const fragment=document.createDocumentFragment();
                for(const token of node.textContent.split(/(\s+)/)){
                    if(!token.trim()){fragment.append(token);continue;}
                    const word=document.createElement('span');
                    word.style.display='inline-block';
                    word.setAttribute('aria-hidden','true');
                    word.textContent=token;
                    fragment.append(word);
                }
                node.replaceWith(fragment);
            }
            gsap.from(heading.querySelectorAll('span'),{y:16,opacity:.15,stagger:.036,duration:.6,ease:'power3.out'});
            gsap.from('.hero-copy p,.hero-copy .pill,.architecture',{opacity:.2,y:12,stagger:.08,duration:.65});
        }
        for(const section of document.querySelectorAll('.market-section')){
            const elements=section.querySelectorAll('h2,.steps li,.category-tile,.market-product,.value-grid li,.review');
            if(elements.length) gsap.from(elements,{y:16,opacity:.45,duration:.6,stagger:.045,ease:'power3.out',scrollTrigger:{trigger:section,start:'top 94%',once:true}});
        }
        const samples=document.querySelectorAll('.material-samples i');
        if(samples.length) gsap.from(samples,{x:index=>45*(index+1),stagger:.12,ease:'none',scrollTrigger:{trigger:'.about',start:'top bottom',end:'center center',scrub:true}});
        const photos=document.querySelectorAll('.category-tile img,.market-product img');
        for(const photo of photos) gsap.from(photo,{clipPath:'inset(0 0 12% 0)',duration:.7,ease:'power2.inOut',scrollTrigger:{trigger:photo,start:'top 95%',once:true}});
        const workflow=document.querySelector('.steps');
        if(workflow) gsap.fromTo(workflow,{'--progress':'0%'},{'--progress':'100%',ease:'none',scrollTrigger:{trigger:workflow,start:'top 90%',end:'bottom 55%',scrub:true}});
        for(const counter of document.querySelectorAll('[data-count]')){
            const value={n:0};
            gsap.to(value,{n:Number(counter.dataset.count),duration:.8,ease:'power2.out',scrollTrigger:{trigger:counter,start:'top 96%',once:true},onUpdate:()=>counter.textContent=Math.round(value.n)});
        }
        const panels=document.querySelectorAll('.bc-main-inner .stat-card,.bc-main-inner .page-header');
        if(panels.length) gsap.from(panels,{y:7,stagger:.04,duration:.35,ease:'power3.out'});
        return ()=>{
            if(heading) for(const word of heading.querySelectorAll('span')) word.replaceWith(word.textContent);
        };
    });
    window.addEventListener('pagehide',e=>{if(!e.persisted) mm.revert();});
})();
document.querySelectorAll('img[data-fallback]').forEach(image => {
    const useFallback = () => {
        image.removeEventListener('error', useFallback);
        image.src = image.dataset.fallback;
    };
    image.addEventListener('error', useFallback);
    if (image.complete && !image.naturalWidth) useFallback();
});
if (window.gsap && window.ScrollTrigger) {
    gsap.matchMedia().add('(prefers-reduced-motion: no-preference)', () => {
        gsap.fromTo('.closing-art .flock', {x:-20}, {x:20, ease:'none',
            scrollTrigger:{trigger:'.sell-close',start:'top bottom',end:'bottom top',scrub:true}});
        gsap.fromTo('.closing-art .ripples', {strokeDashoffset:42}, {strokeDashoffset:0,ease:'none',
            scrollTrigger:{trigger:'.sell-close',start:'top bottom',end:'bottom top',scrub:true}});
    });
}
