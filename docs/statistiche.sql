-- Foreclime · letture delle statistiche anonime (Supabase → SQL Editor → incolla una query → Run)

-- Sezioni più aperte negli ultimi 30 giorni
select page, sum(n) as aperture from usage_daily where day > current_date - 30 group by page order by aperture desc;

-- Aperture al giorno (andamento)
select day, sum(n) filter (where page = 'home') as home, sum(n) as totale from usage_daily group by day order by day desc limit 60;

-- Profili e livelli più scelti (sulla Home, una volta per sessione)
select prof, lvl, sum(n) as sessioni from usage_daily where page = 'home' and day > current_date - 30 group by prof, lvl order by sessioni desc;

-- Lingue e paesi
select lang, cc, sum(n) as sessioni from usage_daily where page = 'home' and day > current_date - 30 group by lang, cc order by sessioni desc;

-- Quota di app installate rispetto al browser
select installed, sum(n) as sessioni from usage_daily where page = 'home' and day > current_date - 30 group by installed;

-- Sezioni mai o quasi mai aperte (candidate da accorpare o togliere)
select page, sum(n) as aperture from usage_daily where day > current_date - 60 group by page having sum(n) < 20 order by aperture;
