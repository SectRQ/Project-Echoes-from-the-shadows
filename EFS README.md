# Handleiding gebruik Camera

#### Hoe start je de applicatie?
* open VSCode,
* download de packages in je terminal met: "pip install -r requirements.txt"
* Als de packages gedownload zijn voer je in de terminal deze command uit: "cd EFS"
* Vervolgens start je de applicatie in de command promp met: "python manage.py runserver"
* Dan krijg je een link te zien met de localhost en kan je de camera aanzetten met de "start" knop.

#### LET OP

Als de camera draait op het IP adress van de camera zelf, dan kan de camera NIET streamen naar het dashboard.

#### Run recognition.py

python EFS/manage.py shell -c "from dashboard import recognition; b=open('tests/sample.jpg','rb').read(); out=recognition.annotate_frame(b); open('tests/out.jpg','wb').write(out); print('wrote tests/out.jpg, size=', len(out))"