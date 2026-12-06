# Tech Radar

Painel de tecnologia com notícias e dados públicos sobre mercado, cripto, segurança, IA, desenvolvimento, espaço e games.

## Executar localmente

Sirva a pasta raiz com qualquer servidor HTTP estático. Por exemplo:

```powershell
py -m http.server 8000
```

Depois, abra `http://localhost:8000`. Em `localhost`, o site usa `data/data.json`; em produção na Vercel, usa `/api/data`.

## Coleta, cache e monitoramento

`/api/data` aplica cache em memória por 10 minutos, usa `data/data.json` como snapshot inicial e mantém os últimos dados válidos de uma seção quando suas fontes falham. O JSON inclui `sourceStatus`, com disponibilidade e falhas parciais; o painel mantém o último estado conhecido e informa as fontes indisponíveis.

`/api/health` retorna o horário e a idade do snapshot, fontes ativas e estado geral. Responde `503` quando os dados estão antigos ou não há fontes saudáveis. Configure o UptimeRobot para consultar `https://tech-radar-coral.vercel.app/api/health` a cada 5 minutos.

As cotações tentam Yahoo Finance e recorrem ao Stooq quando necessário. A segurança combina CISA KEV, EPSS do FIRST.org, CVSS do NVD, Have I Been Pwned e registros agregados do ransomware.live. O painel também consulta status públicos de OpenAI, GitHub, Cloudflare e AWS, métricas da DefiLlama e dados NOAA/ISS. Incidentes de ransomware são alegações de terceiros e não são verificados pelo projeto.

## Rotas, PWA e deploy

`scripts/build.py` gera páginas estáticas por seção, páginas legais, sitemap e os arquivos para instalação/offline. A Vercel usa o `vercel.json`; o workflow de GitHub Pages coleta dados, executa os testes e publica as páginas em URLs versionadas. O domínio usado nos metadados e no sitemap é `tech-radar-coral.vercel.app`.

O service worker mantém o app shell e o último JSON válido no dispositivo. Preferências e notícias salvas também permanecem no `localStorage`; não há sincronização entre dispositivos.

## Testes

```powershell
py -m unittest discover -s tests -v
```

Os testes cobrem parsers RSS/Atom, validação do snapshot, preservação de dados válidos e geração de páginas/sitemap. O workflow sinaliza feeds RSS/Atom que falharem e impede a publicação se nenhuma fonte estiver saudável.

## Pendências antes de ativar serviços externos

- As páginas de privacidade e termos são rascunhos: o operador precisa informar identificação e contato público antes da publicação final.
- Histórico de 1 mês/1 ano depende de escolher e configurar armazenamento durável (por exemplo, Vercel Blob/KV ou Supabase).
- Newsletter, alertas por Telegram/e-mail, analytics, anúncios e consentimento LGPD dependem de provedores, credenciais e política de retenção definidos pelo operador.
- IGDB depende de credenciais da Twitch; sincronização de watchlists depende de autenticação e armazenamento entre dispositivos.
- Feeds autenticados do abuse.ch também dependem da credencial apropriada.
