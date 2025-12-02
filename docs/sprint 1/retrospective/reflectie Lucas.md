# Retrospective — voortgang en leerpunten Lucas

#### Wat ik gedaan heb

##### Onderzoek naar camera
Ik heb verschillende camera-opties vergeleken en besloten dat de ESP32-CAM de beste keuze is op basis van prijs–kwaliteit en performance.

##### Dashboard gebouwd
Ik heb een dashboard ontwikkeld dat de camerastream ophaalt en realtime toont.

##### Netwerkscanner toegevoegd
Binnen het dashboard heb ik een netwerk-scanner ingebouwd die IP-adressen en MAC-adressen van apparaten op het netwerk detecteert en weergeeft.

#### Wat goed ging

##### Keuzeproces: 
Het onderzoek zorgde voor een duidelijke, onderbouwde keuze voor de ESP32-CAM — kosten en prestaties zijn in balans.

##### Integratie: 
De koppeling tussen de camerastream en het dashboard werkt stabiel genoeg voor realtime weergave.

##### Functionaliteit: 
De netwerk-scanner voegt directe waarde toe voor debugging en netwerkoverzicht zonder externe tools.

#### Obstakels en hoe ik ze heb opgelost

Streamstabiliteit — initiale haperingen opgelost door bufferinstellingen en framerate-aanpassingen te finetunen.

Netwerkdetectie — verschillen in responstijd en apparaten vereisten retries en timeouts; ik implementeerde robuustere foutafhandeling.

#### Leerpunten

Hardwarekeuzes vragen altijd een trade-off tussen prijs, beschikbaarheid en ontwikkelgemak — documenteer die trade-offs expliciet.

Realtime streaming vereist aandacht voor netwerklatentie en buffering; testen op verschillende netwerken is essentieel.

Kleine extra features (zoals de netwerkscanner) verhogen de bruikbaarheid veel meer dan verwacht — denk vroeg aan zulke utilities.

#### Verbeterpunten / volgende stappen

Beveiliging: dashboard authenticatie en encryptie (HTTPS, token-based auth).

Opslag & review: mogelijkheid om streams op te nemen en clips terug te kijken.

Prestaties: optimaliseren voor meerdere gelijktijdige streams; eventueel decodering/encoding offload.

Deploy: containerize (Docker) en opschalen, of op een Raspberry Pi draaien voor edge-deployment.

Logging & monitoring: metrics toevoegen (latency, dropped frames) en eenvoudige healthchecks.

Documentatie & tests: installatiehandleiding en unit/integratietests toevoegen.

#### Conclusie

Ik heb een volledige flow opgezet: van bewuste hardwarekeuze tot een praktisch dashboard met extra netwerkfunctionaliteit. 
Dat is een goede basis — met relatief kleine verbeteringen (beveiliging, opslag, schaalbaarheid) kan ik dit project productie-rijp maken of als MVP inzetten voor meer geavanceerde features zoals detectie, Machine-Learning, Facial Recognition of Analytics.