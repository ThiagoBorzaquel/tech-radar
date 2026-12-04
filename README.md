# Tech Radar

Painel estático de tecnologia com notícias e dados públicos sobre mercado, cripto, segurança, IA, espaço e games.

## Executar localmente

Sirva a pasta raiz com qualquer servidor HTTP estático. Por exemplo:

```powershell
py -m http.server 8000
```

Depois, abra `http://localhost:8000`.

## Publicação e atualização automática

O Vercel publica automaticamente cada atualização da branch `main`; como o projeto é estático e o `index.html` está na raiz, não é necessário comando de build.

O workflow em `.github/workflows/update.yml` coleta os dados a cada 10 minutos, atualiza `data/data.json` e publica no GitHub Pages. Quando os dados mudam, ele os envia ao GitHub; essa atualização também aciona uma nova implantação no Vercel.
