# Tech Radar

Painel estático de tecnologia com notícias e dados públicos sobre mercado, cripto, segurança, IA, espaço e games.

## Executar localmente

Sirva a pasta raiz com qualquer servidor HTTP estático. Por exemplo:

```powershell
py -m http.server 8000
```

Depois, abra `http://localhost:8000`.

## Publicação e atualização dos dados

O Vercel publica automaticamente as mudanças de código na branch `main`. Em produção, `/api/data` coleta as fontes públicas sob demanda e usa cache de 10 minutos, com até 60 segundos de atualização em segundo plano.

O workflow em `.github/workflows/update.yml` também coleta e publica os dados a cada 10 minutos no GitHub Pages. Cada publicação usa um nome de arquivo versionado para evitar que o CDN sirva um JSON antigo. Em `localhost`, o site usa `data/data.json`.
