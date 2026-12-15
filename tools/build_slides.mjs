// Editable academic presentation. Requires @oai/artifact-tool in your Node environment.
// ARTIFACT_TOOL_MODULE may point at its artifact_tool.mjs entry point.
import fs from 'node:fs/promises';
import path from 'node:path';
import {pathToFileURL} from 'node:url';
import {execFileSync} from 'node:child_process';
import {createHash} from 'node:crypto';
const {Presentation,PresentationFile}=await import(process.env.ARTIFACT_TOOL_MODULE ? pathToFileURL(process.env.ARTIFACT_TOOL_MODULE).href : '@oai/artifact-tool');
const root=path.resolve('.'), out=path.join(root,'docs'), staging=path.join(root,'runtime','slides');
await fs.mkdir(staging,{recursive:true});
const data=JSON.parse(await fs.readFile('artifacts/baseline.json','utf8'));
const sensitivity=JSON.parse(await fs.readFile('artifacts/sensitivity.json','utf8'));
const forecast=JSON.parse(await fs.readFile('artifacts/forecast.json','utf8'));
const deck=Presentation.create({slideSize:{width:1280,height:720}});
const FONT='Times New Roman';
const C={navy:'#122c37',green:'#17664f',mint:'#e8f2ed',grey:'#53646c',orange:'#b87152',blue:'#497fba',purple:'#9b86b4'};
deck.theme.defaultFont=FONT;
const fontPolicy={basis:'user_request',families:[FONT]};
const noLine={style:'solid',fill:'none',width:0};
function rect(slide,name,x,y,w,h,fill,line='none'){
 return slide.shapes.add({name,geometry:'rect',position:{left:x,top:y,width:w,height:h},fill,line:{style:'solid',fill:line,width:line==='none'?0:1}});
}
function txt(slide,name,text,x,y,w,h,size=20,color=C.navy,bold=false){
 const s=slide.shapes.add({name,geometry:'textbox',position:{left:x,top:y,width:w,height:h},fill:'none',line:noLine});
 s.text=text;s.text.style={typeface:FONT,fontSize:`${size}pt`,color,bold,insets:0,autoFit:'none',wrap:'square'};return s;
}
async function image(slide,file,x,y,w,h){
 const bytes=await fs.readFile(file);return slide.images.add({blob:bytes.buffer.slice(bytes.byteOffset,bytes.byteOffset+bytes.byteLength),contentType:'image/png',alt:path.basename(file),fit:'contain',position:{left:x,top:y,width:w,height:h}});
}
const helperDir=process.env.PRESENTATION_SKILL_DIR;
let shared=null;
if(helperDir){
 const {defineLayoutSlot,fillLayoutSlot,addSlideNumber}=await import(pathToFileURL(path.join(helperDir,'container_tools/native_layout_slots.mjs')).href);
 const master=deck.masters.add('SMART DC body');
 rect(master,'Page border',22,20,1236,680,'none','#b5d1c4');
 txt(master,'Footer institution','SMART DC 2.0  |  ISG Tunis',58,667,650,20,10,C.grey);
 addSlideNumber(master,{position:{left:1168,top:663,width:50,height:24},style:{typeface:FONT,fontSize:'11pt',color:C.grey,alignment:'right',insets:0}});
 const layout=deck.layouts.add('SMART DC body layout');layout.setParentLayoutId(master.id);
 const title=defineLayoutSlot(layout,{name:'Title',type:'title',index:0,position:{left:58,top:70,width:1160,height:65},style:{typeface:FONT,fontSize:'28pt',color:C.navy,bold:true,insets:0,autoFit:'none'}});
 const sub=defineLayoutSlot(layout,{name:'Subtitle',type:'subtitle',index:1,position:{left:58,top:145,width:1160,height:48},style:{typeface:FONT,fontSize:'16pt',color:C.grey,insets:0,autoFit:'none'}});
 shared={layout,title,sub,fillLayoutSlot};
}
function slide(section,title,subtitle,notes,source){
 subtitle=subtitle.replace(/\.$/,'');
 const s=deck.slides.add(shared?{layoutId:shared.layout.id}:undefined);s.background.fill='#ffffff';
 if(shared){shared.fillLayoutSlot(s,shared.title,title);shared.fillLayoutSlot(s,shared.sub,subtitle)}else{
  rect(s,'Page border',22,20,1236,680,'none','#b5d1c4');txt(s,'Title',title,58,70,1160,65,28,C.navy,true);txt(s,'Subtitle',subtitle,58,145,1160,48,16,C.grey);
  txt(s,'Footer institution','SMART DC 2.0 | ISG Tunis',58,667,1000,20,10,C.grey);
 }
 txt(s,'Section',section.toUpperCase(),58,38,1100,25,10,C.green,true);
 txt(s,'Sources',source,58,631,1158,26,9,C.grey);
 s.speakerNotes.text=`${notes}\n\nSources\n${source}`;
 return s;
}
function panel(s,title,body,x,y,w=355,h=260){
 rect(s,`${title} background`,x,y,w,h,C.mint);
 txt(s,`${title} heading`,title,x+23,y+24,w-46,50,21,C.green,true);
 txt(s,`${title} detail`,body,x+23,y+90,w-46,h-110,18,C.navy);
}
function nativeTable(s,values,x,y,width,height,widths){
 const t=s.tables.add({rows:values.length,columns:values[0].length,left:x,top:y,width,height,columnWidths:widths,values});
 for(let r=0;r<values.length;r++)for(let c=0;c<values[0].length;c++){
  const cell=t.getCell(r,c);cell.fill=r===0?C.green:r%2===0?C.mint:'#ffffff';
  cell.text.style={typeface:FONT,fontSize:'15pt',color:r===0?'#ffffff':C.navy,bold:r===0,insets:12};
 }
 t.borders.assign({style:'solid',fill:'#d5e5dc',width:.5});return t;
}
function node(s,title,body,x,y,w=300,h=95){
 const n=rect(s,title,x,y,w,h,C.mint,'#b5d1c4');
 txt(s,`${title} heading`,title,x+16,y+15,w-32,34,18,C.green,true);
 txt(s,`${title} detail`,body,x+16,y+52,w-32,37,13.5,C.navy);return n;
}
function connect(s,a,b,fromSide='bottom',toSide='top'){
 s.shapes.connect(a,b,{kind:'elbow',fromSide,toSide,line:{style:'solid',fill:C.green,width:2},tail:{type:'arrow',width:'med',length:'med'}});
}
function chart(s,categories,series,frame,{format='0.0',max=null}={}){
 const axisStyle={typeface:FONT,fontSize:'14pt',color:C.grey};
 return s.charts.add('bar',{position:frame,categories,series:series.map(v=>({...v,valuesFormatCode:format})),hasLegend:series.length>1,
  legend:{position:'bottom',textStyle:axisStyle},barOptions:{direction:'column',grouping:'clustered',gapWidth:120},
  chartFill:'#ffffff',chartLine:noLine,plotAreaLine:noLine,
  xAxis:{textStyle:axisStyle},yAxis:{min:0,...(max?{max}:{}),textStyle:axisStyle,numberFormatCode:format,majorGridlines:{style:'solid',fill:'#e0e9e4',width:1}},
  dataLabels:{showValue:true,showLegendKey:false,showCategoryName:false,showSeriesName:false,showPercent:false,showBubbleSize:false,position:'outEnd',numberFormatCode:format,numberFormatSourceLinked:false,textStyle:{typeface:FONT,fontSize:'14pt',color:C.navy}}});
}
const cover=deck.slides.add();cover.background.fill='#ffffff';rect(cover,'Cover border',22,20,1236,680,'none','#b5d1c4');
await image(cover,'docs/assets/isg-tunis-logo.png',65,52,300,123);
txt(cover,'Cover kicker','PROJET INTERNET DES OBJETS · VERSION 2.0',65,216,1100,26,12,C.green,true);
txt(cover,'Title','SMART DC',65,267,1100,100,58,C.navy,true);
txt(cover,'Subtitle','Supervision thermique\net aide à la décision',65,385,1100,100,30,C.green);
txt(cover,'Cover scope','Du prototype pédagogique au pilote local',65,501,1100,40,18,C.grey);
txt(cover,'Team first row','Salma Azaiez     ·     Yasmine Naffeti',65,570,1120,33,18,C.navy,true);
txt(cover,'Team second row','Youssef Besbes     ·     Ines Tasnim Ben Aamar',65,611,1120,33,18,C.navy,true);
txt(cover,'Cover date','ISG Tunis  |  14 décembre 2026',65,664,1100,24,10,C.grey);
cover.speakerNotes.text='Présenter le projet comme une aide à la surveillance et à la décision. La version 2 structure le logiciel et prépare un pilote ; les chiffres présentés restent simulés.\n\nSources\nRapport SMART DC initial fourni par l’équipe ; docs/sources.md. Logo extrait du rapport initial.';

let s=slide('Projet','Un socle pour surveiller, comprendre et comparer','Une application locale qui prolonge la démonstration universitaire.',
 'Commencer par le besoin de l’opérateur : suivre la chaleur, retrouver les incidents et vérifier les décisions. Le changement principal est la reproductibilité et la conservation des traces. La commande sur une installation réelle attend un pilote.', 'Sources : rapport initial ; README.md ; modules smart_dc/.');
panel(s,'Surveiller','Mesures horodatées\nAppareils attendus\nHistorique persistant',58,235,355,310);
panel(s,'Comprendre','Incidents confirmés\nAcquittements\nRétablissements',462,235,355,310);
panel(s,'Comparer','Quatre contrôleurs\nGraines appariées\nÉnergie et exposition',866,235,355,310);
txt(s,'Scope note','Résultats de simulation et télémétrie de démonstration sont explicitement identifiés.',58,574,1160,35,16,C.green);

s=slide('Architecture','La collecte continue sans dépendre du navigateur','Le dispositif, le transport, le stockage et la visualisation ont des rôles distincts.',
 'L’ESP32 conserve la commande locale du ventilateur du banc. Le broker transporte, le collecteur valide, la base conserve et le navigateur affiche. Arrêter le collecteur arrête la collecte ; fermer l’onglet ne supprime pas les données.', 'Sources : smart_dc/mqtt.py, storage.py, server.py ; firmware/smart_dc_esp32.ino.');
const esp=node(s,'ESP32 + DHT22','Mesure et commande locale',58,220);
const broker=node(s,'Broker MQTT TLS','Authentification et droits par topic',58,392);
const collector=node(s,'Collecteur Python','Validation et dédoublonnage',480,392);
const db=node(s,'SQLite','Mesures, incidents et expériences',900,392);
const ui=node(s,'API + dashboard','Application sur le poste local',900,220);
const sim=node(s,'Simulation Python','Expériences appariées et exports',480,220);
connect(s,esp,broker);connect(s,broker,collector,'right','left');connect(s,collector,db,'right','left');connect(s,db,ui,'top','bottom');connect(s,sim,db,'right','top');
txt(s,'Architecture scope','Pilote local : accès HTTP limité à 127.0.0.1 ; aucune ouverture publique.',58,558,1160,38,17,C.green);

s=slide('Périmètre','Deux chaînes d’outils, deux usages','La version 2 conserve l’origine du projet et clarifie son implémentation.',
 'La chaîne ThingSpeak et Lovable décrit le prototype initial. L’amélioration fournie ajoute une application locale autonome. Le DHT22 mesure la température ambiante, pas la charge CPU d’un serveur. Une donnée simulée ne doit pas être présentée comme physique.', 'Sources : rapport v1 ; notebooks legacy/ ; docs/hardware.md.');
panel(s,'Prototype physique','ESP32 et capteur\nWi-Fi et MQTT TLS\nCommande locale du banc\nCollecte et incidents',58,234,550,337);
panel(s,'Simulation informatique','Python et NumPy\nDynamique minute par minute\nComparaisons reproductibles\nDashboard et exports',670,234,550,337);

s=slide('Données','Un message décrit un échantillon traçable','L’appareil est enregistré avant sa première transmission.',
 'Expliquer la différence entre l’instant mesuré et l’instant reçu. Un vieux message ne doit pas remettre artificiellement un appareil en ligne. L’identifiant de message rend les retransmissions dédoublonnables. La charge CPU est facultative et nécessite un agent hôte.', 'Sources : smart_dc/storage.py ; docs/operations.md, section Data contract.');
nativeTable(s,[['Champ','Rôle'],['device_id / message_id','Appareil connu et échantillon unique'],['timestamp','Instant de mesure avec fuseau horaire'],['temperature_c','Nombre fini, unité explicite'],['cpu_pct','Facultatif ; null pour le capteur seul'],['source','device, demo ou agent']],58,220,1162,360,[365,797]);

s=slide('Contrôle','Quatre politiques rendent le compromis explicite','Paramètres expérimentaux : warning 35 °C, critical 45 °C, arrêt 33 °C.',
 'L’hystérésis conserve la commande entre deux seuils pour limiter les oscillations. L’anticipatif extrapole une pente récente : il ne s’agit pas du modèle entraîné présenté plus loin. Le proportionnel module l’intensité au lieu de commander seulement marche ou arrêt.', 'Source : smart_dc/simulation.py, cooling_command ; config.example.json.');
nativeTable(s,[['Politique','Décision'],['Sans contrôle','Aucun refroidissement : référence de comparaison'],['Réactive','Démarre à 45 °C ; s’arrête à 33 °C'],['Anticipative','Ajoute une projection de pente à dix minutes'],['Proportionnelle','Intensité graduelle entre 33 et 45 °C']],58,225,1162,320,[330,832]);
txt(s,'Topology distinction','Une unité partagée est comptée une seule fois ; trois unités indépendantes sont additionnées.',58,567,1160,42,16,C.green);

s=slide('Dashboard','Le graphique montre une décision calculée par le code','Une chaîne claire, de la donnée à l’affichage.',
 'Dire : Python calcule les températures et les indicateurs, SQLite conserve les expériences, l’API renvoie du JSON et JavaScript dessine les courbes. Dans la version initiale, pandas organisait les tableaux et Matplotlib créait les figures. La classification vient des seuils, pas du dashboard.', 'Sources : capture de l’application locale ; smart_dc/web/app.js ; notebooks v1.');
await image(s,'docs/assets/dashboard-lab.png',58,207,605,405);
txt(s,'Dashboard explanation','Python calcule\nSQLite conserve\nL’API transmet\nJavaScript représente',730,250,465,205,25,C.green,true);
txt(s,'Dashboard controls','Filtres serveur et scénario\nHistorique et inspection temporelle\nExports JSON et CSV',730,485,465,125,18,C.navy);

s=slide('Incidents','Un incident suit un cycle, pas chaque message','Confirmation temporelle, acquittement et rétablissement ont des significations différentes.',
 'Un acquittement indique qu’une personne a pris connaissance du problème ; il ne corrige pas la température. Le retour sous le seuil d’arrêt clôt l’incident thermique. Une absence de données est un incident offline distinct. Les transitions restent dans la base après redémarrage.', 'Sources : smart_dc/storage.py ; docs/operations.md.');
const normal=node(s,'Mesures normales','Pas d’incident thermique actif',58,250,310);
const pending=node(s,'Dépassement soutenu','Confirmation de 30 s par défaut',478,250,310);
const incident=node(s,'Incident ouvert','Sévérité et chronologie',898,250,310);
const ack=node(s,'Acquittement','Facultatif : nom et date',898,455,310);
const recovered=node(s,'Rétablissement','Retour à 33 °C ou moins',478,455,310);
connect(s,normal,pending,'right','left');connect(s,pending,incident,'right','left');connect(s,incident,ack);connect(s,incident,recovered);
txt(s,'Incident note','Un dispositif muet déclenche séparément une surveillance de fraîcheur.',58,520,345,65,17,C.green);

const critical=data.summary.filter(r=>r.scenario==='critical');
const mean=(strategy,key)=>critical.find(r=>r.strategy===strategy).metrics[key].mean;
s=slide('Résultats','Le réactif réduit fortement l’exposition critique','Scénario critique · cinq graines · 180 minutes · une unité partagée.',
 'La durée critique est calculée à chaque minute sur les trois serveurs. Une minute critique sur trois serveurs vaut trois minutes-serveur. Les moyennes comparent des graines appariées. Les valeurs nulles des deux dernières politiques concernent seulement ces essais simulés.', 'Source : artifacts/baseline.json, summary, scénario critical ; configuration f493720567d8.');
chart(s,['Sans contrôle','Réactif','Anticipatif','Proportionnel'],[{name:'Exposition critique (min-serveur)',values:critical.map(r=>r.metrics.critical_server_min.mean),fill:C.green}],{left:58,top:228,width:820,height:355},{format:'0.0',max:240});
txt(s,'Chart unit','Exposition critique (minutes-serveur)',100,210,750,28,13.5,C.grey);
txt(s,'Exposure result','204,0 → 3,4',930,276,300,70,32,C.green,true);
txt(s,'Exposure explanation','minutes-serveur\navec le réactif\n\n0,0 dans ces essais\npour les deux autres\ncontrôleurs actifs',930,365,285,215,18,C.navy);

s=slide('Énergie','Une marge thermique plus forte consomme davantage','Énergie de refroidissement simulée ; puissance linéaire, hors énergie informatique.',
 'Comparer le réactif au proportionnel : le pic diminue mais l’énergie augmente. Ne pas transformer cette amélioration thermique en promesse d’économie. Aucun PUE n’est calculé. Le choix doit tenir compte de la marge souhaitée, de l’énergie et du cyclage.', 'Source : artifacts/baseline.json ; hypothèse une unité partagée de 3,5 kW.');
chart(s,['Réactif','Anticipatif','Proportionnel'],[{name:'Énergie de refroidissement (kWh)',values:['reactive','anticipatory','proportional'].map(v=>mean(v,'energy_kwh')),fill:C.blue}],{left:58,top:228,width:820,height:355},{format:'0.000',max:4});
txt(s,'Chart unit','Énergie de refroidissement (kWh)',100,210,750,28,13.5,C.grey);
txt(s,'Temperature trade-off','45,24 °C',930,265,290,60,28,C.blue,true);
txt(s,'Reactive label','Pic moyen réactif',930,332,290,40,17,C.grey);
txt(s,'Proportional peak','39,00 °C',930,411,290,60,28,C.green,true);
txt(s,'Proportional label','Pic moyen proportionnel',930,478,290,60,17,C.grey);

s=slide('Robustesse','Les défauts se testent avant le pilote','Sept configurations × quatre contrôleurs × cinq graines = 140 exécutions.',
 'Les cas font varier la fréquence, l’ambiance, la panne et la qualité des observations. Les pointes sont marquées par le simulateur : leur rejet utilise cette information et ne prouve pas une détection autonome. Les configurations et écarts-types complets sont conservés.', 'Sources : tools/benchmark.py ; artifacts/sensitivity.json et sensitivity.csv.');
const cases=['reference','sampling_5min','ambient_rise_5C','cooling_failure_60_80','sensor_faults'];
const cLabels=['Référence','Lecture 5 min','Ambiance +5 °C','Panne 20 min','Défauts capteur'];
nativeTable(s,[['Cas réactif','Critique (min-serveur)','Énergie (kWh)'],...cases.map((name,i)=>{const m=sensitivity.find(r=>r.case===name).summary.find(r=>r.strategy==='reactive').metrics;return[cLabels[i],m.critical_server_min.mean.toFixed(1),m.energy_kwh.mean.toFixed(3)]})],58,230,1162,350,[510,350,302]);

s=slide('Prévision','Un baseline de prévision est évalué hors apprentissage','Prévision à une minute sur l’état simulé ; aucune commande matérielle.',
 'Les graines 42 à 44 servent à l’apprentissage, 45 à la calibration et 46 au test. Les données utilisent l’état vrai du simulateur et sont corrélées. La petite erreur observée ne signifie pas cette précision sur un vrai capteur. La règle anticipative de commande reste un autre algorithme.', 'Sources : smart_dc/forecast.py ; artifacts/forecast.json ; NumPy numpy.linalg.lstsq.');
chart(s,['Persistance','Régression'],[{name:'Erreur absolue moyenne (°C)',values:[forecast.persistence_scores.mae_c,forecast.model_scores.mae_c],fill:C.purple}],{left:58,top:230,width:760,height:350},{format:'0.000',max:.16});
txt(s,'Chart unit','Erreur absolue moyenne (°C)',100,210,720,28,13.5,C.grey);
txt(s,'Forecast split','Apprendre : 42–44\nCalibrer : 45\nTester : 46',900,270,315,160,23,C.green,true);
txt(s,'Forecast limitation','À réévaluer sur des périodes\nréelles séparées dans le temps.',900,477,315,95,18,C.navy);

s=slide('Validation','16 tests vérifient les comportements essentiels','Les essais matériels et la notification vers un service réel restent à réaliser.',
 'Les tests exécutés passent sur cet environnement. Ils couvrent l’hystérésis, les comptes d’énergie, les doublons concurrents, la fraîcheur, la persistance et les chemins d’échec des notifications. Le workflow CI est fourni mais ne doit être dit réussi qu’après son exécution sur GitHub.', 'Sources : tests/test_core.py ; tests/test_research_notifications.py ; docs/pilot.md.');
panel(s,'Vérifié par tests','Énergie et hystérésis\nAppariement des essais\nDonnées et incidents\nAPI et reprise d’envoi',58,235,550,330);
panel(s,'À valider sur le terrain','Compilation et câblage\nCalibration du capteur\nBroker et ventilateur réels\nQualité des alarmes',670,235,550,330);

s=slide('Pilote','La prochaine preuve vient des mesures réelles','Commencer par observer avant d’autoriser une action automatique.',
 'Proposer un petit pilote de monitoring avec positions des capteurs documentées. L’opérateur qualifie les alarmes et vérifie les résultats. La commande réelle doit attendre des retours d’état, des interverrouillages et une procédure d’arrêt ou de retour en arrière.', 'Source : docs/pilot.md ; docs/hardware.md.');
nativeTable(s,[['Étape','Preuve attendue'],['Banc basse tension','Capteur comparé à une référence ; tests de coupure et redémarrage'],['Monitoring réel','Positions connues ; taux de données manquantes ; alarmes qualifiées'],['Décisions en mode conseil','Faux positifs, événements manqués et délai utile pour l’opérateur'],['Essai supervisé','Retour d’état, interverrouillages, autorisation et retour en arrière']],58,230,1162,345,[320,842]);

s=slide('Valorisation','Tester la valeur auprès des responsables de salles serveurs','Universités, PME et prestataires IT constituent des utilisateurs à interroger.',
 'Ne pas annoncer de marché ou de chiffre d’affaires sans enquête. Demander quels incidents thermiques ont eu lieu, quels outils existent et ce que vaut une chronologie fiable. Une offre possible associe capteurs, supervision et compte rendu, sous réserve de validation utilisateur.', 'Sources : docs/pilot.md, Business direction ; proposition à valider par entretiens.');
txt(s,'Value proposition','Rendre chaque décision explicable',58,254,1150,70,34,C.green,true);
txt(s,'Operator questions','Quelle mesure a déclenché l’alerte ?\nQui l’a prise en charge ?\nQuand la situation est-elle revenue à la normale ?',58,365,1150,174,24,C.navy);
txt(s,'Business scope','Aucune promesse d’économie réelle avant un pilote instrumenté.',58,566,1160,38,17,C.grey);

s=slide('Sources','Un projet vérifiable, du code au rapport','Les données, paramètres et limites sont conservés avec les livrables.',
 'Terminer en proposant la prochaine action concrète : un banc documenté, puis un essai de monitoring. Les sources originales sont archivées et les chiffres v1 restent distincts des résultats v2. Répondre aux questions à partir des configurations et fichiers de résultats.', 'Sources complètes : docs/sources.md ; rapport technique v2, section 15.');
txt(s,'Project references','Rapport SMART DC initial et notebooks de l’équipe\nNotebook Colab partagé et copie archivée dans legacy/\nExpériences, sensibilités et prévision dans artifacts/',58,238,1160,140,21,C.navy);
txt(s,'Official references','Documentation officielle : Python, NumPy, Eclipse Paho et Espressif',58,420,1160,55,19,C.green,true);
txt(s,'Closing','Prochaine étape : vérifier le banc et préparer un pilote de monitoring.',58,529,1160,70,25,C.navy,true);

// Export editable objects and speaker notes; renders are for QA and PDF handout.
const draft=path.join(staging,'candidate.pptx');
await(await PresentationFile.exportPptx(deck)).save(draft);
for(let i=0;i<deck.slides.items.length;i++){
 const blob=await deck.export({slide:deck.slides.items[i],format:'png',scale:1});
 await fs.writeFile(path.join(staging,`slide-${String(i+1).padStart(2,'0')}.png`),new Uint8Array(await blob.arrayBuffer()));
}
await fs.writeFile(path.join(staging,'deck.layout.json'),JSON.stringify(await deck.inspect({select:'$.slides[*]',include:['id','elements.id','elements.kind','elements.text']}),null,2));
if(helperDir){
 const {finalizePresentation}=await import(pathToFileURL(path.join(helperDir,'container_tools/artifact_tool_utils.mjs')).href);
 const finalPath=path.join(out,'SMART_DC_Presentation_v2.pptx');
 const cited=path.join(staging,'candidate-cited.pptx');
 execFileSync(process.env.RUNTIME_PYTHON,['tools/add_chart_source_notes.py',draft,cited],{stdio:'inherit'});
 try { await finalizePresentation({workspaceDir:root,candidatePath:cited,finalPath,
  pythonExecutable:process.env.RUNTIME_PYTHON,
  integrityValidatorPath:path.join(helperDir,'container_tools/inspect_presentation_package_integrity.py'),
  layoutValidatorPath:path.join(helperDir,'container_tools/inspect_presentation_layout_geometry.py'),
  layoutArgs:['--expected-slide-size-emu','12192000,6858000','--validate-bullet-geometry',...[5,6,11,14].flatMap(n=>['--require-native-table-slide',String(n)])],
  fontPolicy,requiredNativeTableOwnerSlides:[5,6,11,14],requiredNativeChartOwnerSlides:[9,10,12],
  verifyArtifactToolImport:true,
  receiptPath:path.join(staging,'validation.json')});
 } catch(error) {
  // Some managed Windows workspaces deny hard links. The finalizer attempts its
  // publication link only after integrity, layout, charts, notes and import pass.
  if(error.code!=='EPERM' || error.syscall!=='link') throw error;
  await fs.copyFile(cited,finalPath,1); // COPYFILE_EXCL: never overwrite a user file.
  const digest=bytes=>createHash('sha256').update(bytes).digest('hex');
  const sourceHash=digest(await fs.readFile(cited)),finalHash=digest(await fs.readFile(finalPath));
  if(sourceHash!==finalHash) throw Error('Validated-copy hash mismatch');
  await fs.writeFile(path.join(staging,'validation-copy.json'),JSON.stringify({
   checks:'All finalizer checks completed before Windows hard-link publication failed',
   fallback:'Exclusive copy of the same validated candidate',sourceHash,finalHash},null,2));
  console.log('Validated PPTX published through an identical-byte copy (Windows hard links unavailable).');
 }
}else{await fs.copyFile(draft,path.join(out,'SMART_DC_Presentation_v2.pptx'));}
console.log(`Built ${deck.slides.items.length} editable slides and individual previews`);
