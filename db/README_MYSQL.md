# MySQL setup (EVSU-VMS)

1. `mysql -u root -p < db/01_before_migrate.sql`   (edit the CHANGE_ME passwords first)
2. Windows cmd:
   ```
   set DB_USER=evsu_migrator
   set DB_PASSWORD=<migrator password>
   python manage.py migrate
   python manage.py setup_roles
   ```
3. `mysql -u root -p < db/02_after_migrate.sql`
4. Run the app as the limited account:
   ```
   set DB_USER=evsu_app
   set DB_PASSWORD=<app password>
   python manage.py runserver
   ```
Moving existing SQLite data: BEFORE switching settings, run
`python manage.py dumpdata --natural-foreign --natural-primary -e contenttypes -e auth.permission -o data.json`,
then after step 2 (migrate) load it with the migrator account: `python manage.py loaddata data.json`
(or just `python manage.py seed_demo` for demo data).
Production: set DJANGO_DEBUG=0, DJANGO_SECRET_KEY, DJANGO_ALLOWED_HOSTS.
