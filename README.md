# Tech Radar

Painel estático de tecnologia com notícias e dados públicos sobre mercado, cripto, segurança, IA, espaço e games.

## Executar localmente

Sirva a pasta raiz com qualquer servidor HTTP estático. Por exemplo:

```powershell
py -m http.server 8000
```

Depois, abra `http://localhost:8000`.

## Publicar no Vercel

Importe o repositório `ThiagoBorzaquel/tech-radar` no Vercel. Como o projeto é estático e o `index.html` está na raiz, não é necessário comando de build; deixe a pasta de saída como `.`.

O workflow em `.github/workflows/update.yml` também atualiza os dados periodicamente e publica no GitHub Pages.
