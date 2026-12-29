/* Local preview. Use HUD's original Web Mercator coordinates without joining
   to external geography, altering polygons or inferring property status. */
(() => {
  "use strict";
  const $ = id => document.getElementById(id);
  let year,release,version=0;
  const file=k=>"data/hud-"+year+"/"+k+".geojson";
  const places = {
    Alaska:[63,-152,4], Hawaii:[20.8,-157,7],
    "Puerto Rico":[18.2,-66.4,9], Boston:[42.35,-71.08,11], Chicago:[41.86,-87.7,10],
    "Los Angeles":[34.015,-118.29,10], Miami:[25.81,-80.23,11],
    "New York":[40.74,-73.98,11], Seattle:[47.6,-122.32,11], Tucson:[32.23,-110.96,11]
  };
  const titles = {qct:"Qualified Census Tract",sa:"Metro DDA",nm:"Nonmetro DDA"};
  const kinds = Object.keys(titles);
  const colors = Object.fromEntries(kinds.map(k => [k,getComputedStyle(document.documentElement).getPropertyValue("--"+k).trim()]));
  const map = L.map("map",{zoomSnap:0.25,minZoom:2,maxZoom:18,zoomAnimation:false,worldCopyJump:true,attributionControl:false});
  L.control.attribution({prefix:false}).addAttribution("HUD · U.S. Census Bureau").addTo(map);
  const base = L.tileLayer("https://tile.openstreetmap.org/{z}/{x}/{y}.png",{
    attribution:'© <a href="https://www.openstreetmap.org/copyright">OpenStreetMap</a> contributors'
  }).addTo(map);
  const canvas = L.DomUtil.create("canvas","leaflet-layer",map.getPane("overlayPane"));
  canvas.style.pointerEvents = "none";
  const ctx = canvas.getContext("2d");
  const rows = [];
  let visible = [], selected = null, loaded = false, frame = 0, tiles = false;
  const status = text => { $("status").textContent = text; $("status").hidden = !text; };
  base.on("tileload",()=>{tiles=true;});
  base.on("load",()=>{if(!tiles && loaded) status("Street map unavailable. HUD boundaries are still visible.");});

  function parse(feature) {
    const p = feature.properties, g = feature.geometry;
    const kind = p.GEOID ? "qct" : p.DDA_TYPE.toLowerCase();
    if (!titles[kind] || !["Polygon","MultiPolygon"].includes(g.type)) throw Error("Unexpected HUD layer");
    const code = p.GEOID || p.ZCTA5, name = p.NAME || p.DDA_NAME;
    const label = (kind==="sa"?"ZIP area ":kind==="nm"?"County code ":"Tract ID ")+code;
    const bounds = new L.Bounds(), polygons = g.type==="Polygon"?[g.coordinates]:g.coordinates;
    // A local origin preserves fine detail when zoomed in.
    const [x0,y0] = polygons[0][0][0];
    const path = new Path2D();
    for (const polygon of polygons) for (const ring of polygon) {
      for (let i=0;i<ring.length;i++) {
        const [x,y] = ring[i];
        bounds.extend(L.point(x,y));
        if (!i) path.moveTo(x-x0,y0-y);
        else path.lineTo(x-x0,y0-y);
      }
      path.closePath();
    }
    return {kind,code,label,name,bounds,path,x0,y0,market:p.DDA_CODE,
      text:[code,name,p.DDA_CODE].join(" ").toLowerCase()};
  }

  const projection = L.Projection.SphericalMercator;
  const ll = pt => projection.unproject(pt);
  function draw() {
    frame = 0;
    const size = map.getSize(), dpr = Math.min(devicePixelRatio||1,2);
    const width = Math.round(size.x*dpr), height = Math.round(size.y*dpr);
    if (canvas.width!==width || canvas.height!==height) {
      canvas.width=width; canvas.height=height;
      canvas.style.width=size.x+"px"; canvas.style.height=size.y+"px";
    }
    L.DomUtil.setPosition(canvas,map.containerPointToLayerPoint([0,0]));
    ctx.resetTransform();
    ctx.clearRect(0,0,width,height);
    const windowBounds = map.getBounds();
    const start = projection.project(windowBounds.getNorthWest());
    const view = L.bounds(start,projection.project(windowBounds.getSouthEast()));
    const scale = dpr*map.options.crs.scale(map.getZoom())/(2*Math.PI*projection.R);
    const active = new Set(kinds.filter(k=>$(k).checked));
    // QCTs draw last. All three layers retain their original outlines.
    visible = rows.filter(r=>active.has(r.kind) && view.intersects(r.bounds));
    function paint(r,focus) {
      ctx.setTransform(scale,0,0,scale,(r.x0-start.x)*scale,(start.y-r.y0)*scale);
      ctx.fillStyle=colors[r.kind]+(focus?"b5":"73");
      ctx.strokeStyle=focus?"#102a45":colors[r.kind];
      ctx.lineWidth=(focus?3:map.getZoom()<7?0.45:1.1)*dpr/scale;
      ctx.lineJoin="round";
      ctx.fill(r.path,"evenodd");
      ctx.stroke(r.path);
    }
    for (const r of visible) paint(r,false);
    if (selected && visible.includes(selected)) paint(selected,true);
    ctx.resetTransform();
  }
  function queue() { if(!frame) frame=requestAnimationFrame(draw); }
  map.on("moveend resize",queue);
  map.on("move",()=>{if(map.getZoom()>=8) queue();});
  map.on("popupclose",()=>{selected=null;queue();});
  function jump() {
    removeOutline();
    clearAddress();
    if ($("place").value==="United States") {
      map.closePopup();
      map.fitBounds([[24,-125],[50,-66]],{padding:[12,12],animate:false});
      return;
    }
    const [lat,lng,z] = places[$("place").value];
    map.closePopup();
    map.setView([lat,lng],z,{animate:false});
  }
  $("place").onchange = jump;
  map.on("dragstart",()=>{$("place").value="";});
  map.on("resize",()=>{
    if($("place").value==="United States" && !pin) jump();
  });

  function show(r,at) {
    map.closePopup();
    selected=r;
    const card=document.createElement("div");
    function line(tag,value) {
      const el=document.createElement(tag);
      el.textContent=value;
      card.append(el);
      return el;
    }
    if (r) {
      card.className=r.kind;
      line("strong",titles[r.kind]);
      line("b",r.name);
      line("p",r.label);
      if(r.market) line("p","HUD market "+r.market);
      if(r.kind!=="qct" && release.excludesQct) line("p","HUD excludes QCTs within this outline from the DDA.");
      line("small","HUD · "+year+" designation file");
    } else {
      line("b","No visible area selected");
      line("p","Check the active layers or zoom in. A blank spot alone cannot confirm a designation.");
    }
    const link=line("a","Check HUD’s map ↗");
    link.href="https://www.huduser.gov/portal/sadda/sadda_qct.html";
    link.target="_blank"; link.rel="noopener";
    L.popup({maxWidth:245}).setLatLng(at).setContent(card).openOn(map);
    queue();
  }
  function hit(at) {
    const pt=projection.project(at);
    for(let i=visible.length-1;i>=0;i--) {
      const r=visible[i];
      if (r.bounds.contains(pt) && ctx.isPointInPath(r.path,pt.x-r.x0,r.y0-pt.y,"evenodd")) return r;
    }
  }
  map.on("click",e=>{ if(loaded) show(hit(e.latlng),e.latlng); });
  map.on("mousemove",e=>{ map.getContainer().style.cursor=hit(e.latlng)?"pointer":""; });
  const main=document.querySelector("main");
  function menu(open) {
    main.classList.toggle("open",open);
    $("toggle").setAttribute("aria-expanded",String(open));
    $("toggle").textContent=open?"View map":"Layers & search";
  }
  $("toggle").onclick=()=>{
    const opening=!main.classList.contains("open");
    menu(opening);
    if(opening) document.querySelector("aside").scrollTop=0;
  };
  function update() {
    map.closePopup();
    for (const k of kinds) $("key-"+k).hidden=!$(k).checked;
    if(loaded) status(kinds.some(k=>$(k).checked)?"":"All layers are off");
    queue();
  }
  for(const k of kinds) $(k).onchange=update;
  $("all").onclick=()=>{for(const k of kinds) $(k).checked=true;update();};

  const search=$("search"), results=$("results");
  // Reference outlines only. Never clip, filter or intercept clicks on HUD areas.
  map.createPane("reference").style.cssText="z-index:410;pointer-events:none";
  let outline, outlineLabel, geography, geographyRequest, searchVersion=0;
  function removeOutline() {
    if(!outline) return;
    outline.remove();
    outline=null;
    $("outline").hidden=true;
    if(search.value===outlineLabel) search.value="";
  }
  $("remove-outline").onclick=removeOutline;
  function selectOutline(item) {
    clearSearch(); menu(false); search.blur(); map.closePopup();
    $("place").value="";
    search.value=outlineLabel=item.label;
    const style={pane:"reference",interactive:false,fill:false,smoothFactor:0.3};
    // Keep both sides of the Aleutians together across the date line.
    const coordsToLatLng=([lng,lat])=>L.latLng(lat,item.state==="AK" && lng>0?lng-360:lng);
    const line=options=>L.geoJSON(item.geometry,{coordsToLatLng,style:{...style,...options}});
    const halo=line({color:"#fff",weight:6,opacity:0.9});
    const edge=line({color:"#112d4c",weight:3,dashArray:"8 5"});
    outline=L.featureGroup([halo,edge]).addTo(map);
    $("outline-name").textContent=item.caption;
    $("outline").hidden=false;
    const bottom=map.getSize().y-$("outline").offsetTop;
    map.fitBounds(outline.getBounds(),{paddingTopLeft:[25,66],paddingBottomRight:[25,bottom+12],maxZoom:14,animate:false});
  }
  const normalize=s=>s.normalize("NFD").replace(/[\u0300-\u036f]/g,"").toLowerCase()
    .replace(/[.'’]/g,"").replace(/[^a-z0-9]+/g," ").trim();
  async function loadGeography() {
    const [states,counties,districts,meta]=await Promise.all(
      ["choropleth-state","choropleth-county","choropleth-district","meta"].map(async name=>{
        const response=await fetch("data/"+name+".json");
        if(!response.ok) throw Error(name);
        return response.json();
      }));
    const names=Object.fromEntries(states.features.map(({properties:p})=>[p.state,p.name]));
    const congress=meta.boundaryVintage.split(" (")[0];
    const index=[];
    for(const {properties:p,geometry} of counties.features) {
      const label=p.county+", "+p.state;
      const short=p.county.replace(/ (County|Parish|Borough|Municipio|Census Area)$/i,"");
      const keys=[label,short+" "+p.state,p.county+" "+names[p.state],short+" "+names[p.state]];
      index.push({label,caption:label,state:p.state,geometry,keys:keys.map(normalize)});
    }
    for(const {properties:p,geometry} of districts.features) {
      const [state,num]=p.district.split("-");
      const number=num==="AL"?"at large":String(Number(num));
      const keys=[p.district,state+num,state+number,state+" "+number,names[state]+" "+number,
        names[state]+" "+num,names[state]+" congressional district "+number];
      index.push({label:p.district,caption:p.district+" · "+congress,state,geometry,keys:keys.map(normalize)});
    }
    return index;
  }
  function outlineMatches(term) {
    const key=normalize(term);
    if(!geography || !key) return [];
    return geography.filter(item=>item.keys.some(k=>k.includes(key))).sort((a,b)=>
      Number(b.keys.includes(key))-Number(a.keys.includes(key)) ||
      Number(b.keys.some(k=>k.startsWith(key)))-Number(a.keys.some(k=>k.startsWith(key))) ||
      a.label.localeCompare(b.label));
  }
  const zipPattern=/^\d{5}(?:-\d{4})?$/;
  let zipViews;
  function directory() {
    return zipViews ??= fetch("data/zip-views.json").then(response=>{
      if(!response.ok) throw Error("ZIP directory unavailable");
      return response.json();
    }).catch(()=>{zipViews=null; return null;});
  }
  function zipLabel(code,view) {
    return "ZIP "+code+(view.at(-1)?" · "+view.at(-1):"")+(view.length===3?" (approximate)":"");
  }
  let zipRequest=0;
  async function lookupZip(input,output,navigate) {
    const id=++zipRequest, term=input.value.trim(), code=term.slice(0,5);
    output.replaceChildren("Finding ZIP "+code+"…");
    output.hidden=false;
    const views=await directory();
    if(id!==zipRequest || term!==input.value.trim() || output.hidden) return;
    const view=views?.[code], gap=release.gaps.find(g=>g.zip===code);
    output.replaceChildren();
    if(view) {
      const label=zipLabel(code,view);
      const zoom=()=>{
        clearSearch(); menu(false); input.blur(); map.closePopup();
        $("place").value="";
        search.value=code;
        if(view.length===5) map.fitBounds([[view[0],view[1]],[view[2],view[3]]],
          {padding:[32,32],maxZoom:15,animate:false});
        else map.setView([view[0],view[1]],12,{animate:false});
        const card=document.createElement("div");
        card.className="uncertain";
        const title=document.createElement("b");
        title.textContent=label;
        const note=document.createElement("small");
        note.textContent=gap?.text || "A ZIP code alone cannot confirm a QCT or DDA. Select a shaded area to see its HUD record.";
        card.append(title,note);
        L.popup({maxWidth:230,autoPan:false}).setLatLng(map.getCenter()).setContent(card).openOn(map);
      };
      if(navigate) return zoom();
      const button=document.createElement("button");
      button.type="button"; button.textContent="Zoom to "+label; button.onclick=zoom;
      output.append(button);
    } else {
      output.textContent=views?"No mapped location for ZIP "+code+". Try a street address.":"ZIP search unavailable. Please try again.";
    }
    if(gap) output.append(gap.text);
    // A county identifier can have the same digits as an unrelated ZIP.
    if(input===search && loaded) for(const row of rows) {
      if(row.kind==="sa" && row.code===code) addArea(row);
    }
  }
  function addArea(r) {
    const button=document.createElement("button");
    button.textContent=r.name+" · "+r.label;
    button.onclick=()=>choose(r);
    results.append(button);
  }
  function choose(r) {
    removeOutline();
    clearAddress(); address.value=""; results.hidden=true; menu(false); search.blur();
    $(r.kind).checked=true; update();
    $("place").value="";
    const bounds=L.latLngBounds(ll(r.bounds.min),ll(r.bounds.max));
    map.fitBounds(bounds,{padding:[38,38],maxZoom:14,animate:false});
    show(r,bounds.getCenter());
  }
  async function find(submit=false) {
    const request=++searchVersion;
    const term=search.value.trim().toLowerCase();
    results.replaceChildren();
    results.hidden=!term;
    if(!term) return;
    if(zipPattern.test(term)) return lookupZip(search,results,false);
    const byName=/[a-z]/i.test(term);
    if(byName && !geography) {
      results.textContent="Loading counties and congressional districts…";
      try {
        geography=await (geographyRequest ??= loadGeography());
      } catch {
        geographyRequest=null;
      }
      if(request!==searchVersion || results.hidden || term!==search.value.trim().toLowerCase()) return;
      results.replaceChildren();
      if(!geography) results.append("County and district search unavailable. Try again. ");
    }
    const outlines=byName?outlineMatches(term):[];
    for(const item of outlines.slice(0,20)) {
      const button=document.createElement("button");
      button.textContent=item.label===item.caption?item.label:"Congressional district "+item.caption;
      button.onclick=()=>selectOutline(item);
      results.append(button);
    }
    const items=rows.filter(r=>r.text.includes(term)).sort((a,b)=>
      Number(b.code===term)-Number(a.code===term)||Number(b.code.startsWith(term))-Number(a.code.startsWith(term))||a.name.localeCompare(b.name));
    if(!loaded) results.append($("status").textContent);
    else if(!items.length && !outlines.length && !results.textContent) results.textContent="Try a county, district (VA-11), ZIP, 11-digit tract ID or HUD area name.";
    items.slice(0,40).forEach(addArea);
    if(items.length>40 || outlines.length>20) results.append("Type more to narrow the list.");
    if(submit) results.querySelector("button")?.click();
  }
  search.oninput=search.onfocus=()=>find();
  search.onkeydown=e=>{
    if(e.key==="Enter" && zipPattern.test(search.value.trim())) {
      e.preventDefault(); return lookupZip(search,results,true);
    }
    if(e.key==="Enter") { e.preventDefault(); find(true); }
    if(e.key==="ArrowDown" && !results.hidden) results.querySelector("button")?.focus();
  };
  let activeHelp, pinnedHelp=false;
  function closeHelp() {
    if(!activeHelp) return;
    activeHelp.querySelector(".tip").hidden=true;
    activeHelp.querySelector("button").setAttribute("aria-expanded","false");
    activeHelp=null;
    pinnedHelp=false;
  }
  for(const help of document.querySelectorAll(".help")) {
    const button=help.querySelector("button"), tip=help.querySelector(".tip");
    function showHelp() {
      closeHelp();
      activeHelp=help;
      tip.hidden=false;
      button.setAttribute("aria-expanded","true");
      const panel=help.closest("aside").getBoundingClientRect();
      const pos=button.getBoundingClientRect();
      tip.classList.toggle("above",pos.top-panel.top>=tip.offsetHeight);
    }
    button.onpointermove=e=>{if(e.pointerType==="mouse" && tip.hidden) showHelp();};
    help.onpointerleave=()=>{if(activeHelp===help && !pinnedHelp && !help.contains(document.activeElement)) closeHelp();};
    button.onclick=()=>{
      if(activeHelp===help && pinnedHelp) return closeHelp();
      showHelp();
      pinnedHelp=true;
    };
    help.onfocusout=e=>{if(activeHelp===help && !help.contains(e.relatedTarget)) closeHelp();};
  }
  document.addEventListener("pointerdown",e=>{if(!activeHelp?.contains(e.target)) closeHelp();});
  document.addEventListener("keydown",e=>{
    if(e.key!=="Escape") return;
    if(activeHelp) {
      if(activeHelp.contains(document.activeElement)) activeHelp.querySelector("button").focus();
      closeHelp();
    } else { results.hidden=true; menu(false); }
  });

  async function read(key,count) {
    const response=await fetch(file(key));
    if (!response.ok) throw Error(key);
    const data=await response.json();
    if(data.crs?.properties?.name!=="EPSG:3857" || data.features.length!==count) throw Error(key);
    const parsed=data.features.map(parse);
    if(parsed.some(r=>key==="qct"?r.kind!=="qct":r.kind==="qct")) throw Error(key);
    return parsed;
  }
  const address=$("address"), matches=$("matches");
  let pin=null, cancelRequest=null;
  function clearAddress() {
    zipRequest++;
    cancelRequest?.();
    matches.replaceChildren();
    if(pin) { pin.remove(); pin=null; map.closePopup(); }
  }
  function clearSearch() {
    removeOutline();
    clearAddress();
    address.value=search.value="";
    results.replaceChildren(); results.hidden=true;
  }
  function reset() {
    clearSearch();
    for (const k of kinds) $(k).checked=true;
    $("place").value="United States";
    menu(false); update(); jump();
  }
  $("reset").onclick=reset;
  address.oninput=clearAddress;

  // Test the original HUD outlines, including layers currently hidden from view.
  // Use local coordinates as in draw(), never a screen pixel or a mailing ZIP.
  function locate(match) {
    const at=L.latLng(match.coordinates.y,match.coordinates.x);
    const point=projection.project(at);
    const hits=[];
    let edge=false;
    ctx.save();
    ctx.resetTransform();
    ctx.lineWidth=0.1;
    for(const r of rows) {
      if (!r.bounds.contains(point)) continue;
      const x=point.x-r.x0, y=r.y0-point.y;
      if(ctx.isPointInStroke(r.path,x,y)) edge=true;
      if(ctx.isPointInPath(r.path,x,y,"evenodd")) hits.push(r);
    }
    ctx.restore();
    const tract=hits.find(r=>r.kind==="qct");
    const dda=hits.find(r=>r.kind!=="qct");
    const gap=release.gaps.find(g=>g.zip===match.addressComponents?.zip);
    const ambiguous=edge || hits.length>Number(!!tract)+Number(!!dda);
    const area=ambiguous?null:tract||dda;
    let verdict="No QCT or DDA shown";
    let detail="No matching shape in the two HUD files.";
    if(ambiguous) {
      verdict="Boundary uncertain"; detail="The point touches a boundary or several records. Check HUD’s map.";
    } else if(tract) {
      verdict="In a QCT";
      detail=tract.name+" · "+tract.code;
      if(release.excludesQct) detail+=". HUD excludes QCTs from DDAs.";
      else if(dda) {verdict="QCT and DDA shapes overlap";detail+=" · "+dda.name;}
    } else if(dda) {
      verdict="In a "+(dda.kind==="sa"?"metro":"nonmetro")+" DDA";
      detail=dda.name+" · "+dda.label+". No QCT shown.";
    } else if(gap) {
      verdict="DDA uncertain"; detail="No QCT shown.";
    }
    if(gap) detail+=" "+gap.text;
    removeOutline(); clearAddress(); menu(false); address.blur();
    results.hidden=true; search.value="";
    $("place").value="";
    for(const k of kinds) $(k).checked=true;
    update();
    map.setView(at,16,{animate:false});
    const card=document.createElement("div");
    card.className=area?.kind || "uncertain";
    function add(tag,text) {
      const el=document.createElement(tag);
      el.textContent=text; card.append(el); return el;
    }
    add("strong",year+" · "+verdict);
    add("b",match.matchedAddress);
    add("p",detail);
    add("small","Estimated pin · Check the street and location.");
    const link=add("a","Check HUD’s map ↗");
    link.href="https://www.huduser.gov/portal/sadda/sadda_qct.html";
    link.target="_blank"; link.rel="noopener";
    pin=L.marker(at,{title:match.matchedAddress,alt:"Estimated address location"}).addTo(map);
    pin.bindPopup(card,{maxWidth:250,autoPanPaddingTopLeft:[12,62]}).openPopup();
    matches.textContent=match.matchedAddress+" · "+year+" · "+verdict+" at the estimated location.";
    if(gap) matches.append(" · "+gap.text);
  }
  function showMatches(data) {
    matches.replaceChildren();
    if(!Array.isArray(data)) {
      matches.textContent="Census lookup unavailable. Try again or use HUD’s map.";
      return;
    }
    const options=data.filter(r=>typeof r?.matchedAddress==="string" &&
      Number.isFinite(r.coordinates?.x) && Math.abs(r.coordinates.x)<=180 &&
      Number.isFinite(r.coordinates?.y) && Math.abs(r.coordinates.y)<=85);
    if(!options.length) {
      matches.textContent="No address matched. Try the street number and name with a ZIP code or with the city and state. Leave out apartment numbers.";
    } else if(options.length===1) locate(options[0]);
    else {
      matches.textContent="Choose a Census match";
      for(const m of options) {
        const b=document.createElement("button");
        b.type="button"; b.textContent=m.matchedAddress; b.onclick=()=>locate(m);
        matches.append(b);
      }
    }
  }
  $("address-form").onsubmit=e=>{
    e.preventDefault();
    if(!loaded) return;
    clearAddress(); map.closePopup(); results.hidden=true;
    const query=address.value.trim();
    if(zipPattern.test(query)) return lookupZip(address,matches,true);
    if(!query) {matches.textContent="Enter a street address.";return;}
    if(!/\d/.test(query) || !/[a-z]/i.test(query)) {
      matches.textContent="Include a street number and name, plus city and state or ZIP.";
      return;
    }
    matches.textContent="Looking up the address…";
    const f=document.createElement("iframe");
    f.hidden=true; f.setAttribute("sandbox","allow-scripts");
    f.src="census-address.html";
    const timeout=setTimeout(()=>finish(null),15000);
    function cancel() {
      clearTimeout(timeout); window.removeEventListener("message",receive);
      f.remove(); cancelRequest=null;
    }
    function finish(data) { cancel(); showMatches(data); }
    function receive(event) {
      if(event.source===f.contentWindow && event.origin==="null") finish(event.data);
    }
    cancelRequest=cancel;
    window.addEventListener("message",receive);
    f.onload=()=>f.contentWindow?.postMessage(query,"*");
    document.body.append(f);
  };

  function configure() {
    document.title=year+" QCT & DDA Explorer · LIHTC Tracker";
    document.querySelectorAll("[data-year]").forEach(el=>el.textContent=year);
    for(const k of ["qct","dda"]) {
      const a=$("download-"+k);
      a.href=file(k); a.download="HUD-"+k.toUpperCase()+"-"+year+".geojson";
    }
    $("catalog").href="https://www.huduser.gov/portal/datasets/qct.html#year"+year;
    $("notice").href=release.notice;
    $("gaps").replaceChildren();
    for(const gap of release.gaps) {
      const node=document.createElement("section");
      const title=document.createElement("b"), p=document.createElement("p"), a=document.createElement("a");
      title.textContent=gap.title; p.textContent=gap.text+" ";
      a.href=gap.url; a.target="_blank"; a.rel="noopener"; a.textContent="See the list ↗";
      p.append(a); node.append(title,p); $("gaps").append(node);
    }
    $("exclusion").hidden=!release.excludesQct;
  }
  async function loadYear() {
    const id=++version;
    year=$("year").value; release=window.areaReleases[year];
    loaded=false; $("go").disabled=true;
    clearSearch(); map.closePopup(); rows.length=visible.length=0; selected=null;
    configure(); queue(); status("Loading HUD’s boundaries…");
    try {
      const groups=await Promise.all(["dda","qct"].map(k=>read(k,release.counts[k])));
      if(id!==version) return;
      for(const group of groups) rows.push(...group);
      loaded=true; $("go").disabled=false; update();
      if(!results.hidden && !zipPattern.test(search.value.trim()) && (!geographyRequest || geography)) find();
    } catch(err) {
      if(id===version) status("HUD boundaries unavailable. Reload to retry.");
      console.error(err);
    }
  }
  const years=Object.keys(window.areaReleases).sort().reverse();
  for(const y of years) $("year").add(new Option("Designation year · "+y,y));
  $("year").hidden=years.length<2;
  $("year").onchange=loadYear;
  reset(); loadYear();
})();
