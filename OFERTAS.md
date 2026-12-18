# Como as ofertas são atualizadas

Tudo roda na Action **Atualizar ofertas** (`.github/workflows/atualizar-ofertas.yml`).

## 1. Ofertas novas só com o link de afiliado

1. Abra `novas_ofertas.txt` no GitHub (ícone de lápis).
2. Cole um link de afiliado da Shopee por linha, por exemplo `https://s.shopee.com.br/5AhtdWCVeW`.
3. Faça o commit.

Em cerca de 1 minuto a oferta aparece no `offers.json` com título, preço, imagem e o
seu link de afiliado. Links que derem erro continuam no arquivo, com o motivo numa
linha `# erro:` logo acima.

### Configuração (uma vez só)

A Action usa a API oficial do programa de afiliados da Shopee:

1. Em affiliate.shopee.com.br, abra a área **Open API** e solicite acesso, se ainda não tiver.
2. Copie o **App ID** e o **App Secret**.
3. Neste repositório, vá em **Settings → Secrets and variables → Actions → New repository secret**
   e crie `SHOPEE_APP_ID` e `SHOPEE_APP_SECRET`.

Nunca cole o App Secret em arquivos do repositório nem em conversas.

## 2. Imagens hospedadas no GitHub

Toda imagem que ainda não está aqui (da Shopee, do Firebase ou de qualquer site,
ou uma foto enviada para `images/inbox/` e citada no JSON como `"images/inbox/foto.jpg"`)
é baixada, convertida para WebP (até 800 px) e salva em `images/`. O link no JSON
passa a ser:

`https://cdn.jsdelivr.net/gh/ferfilho1310/encontreinashopeeoffers@<commit>/images/<código>.webp`

O link fica fixado no commit, então nunca muda de conteúdo e a CDN guarda em cache
para sempre. Como continua absoluto, as versões antigas do app seguem funcionando.

### Migração das imagens atuais do Firebase

Rode uma vez à mão: **Actions → Atualizar ofertas → Run workflow**. Se alguma imagem
falhar (aviso no resumo da execução), o link antigo fica como está. Isso acontece se o
bucket do Firebase estiver bloqueado; nesse caso, ative o plano Blaze só para a migração
ou envie a foto por `images/inbox/`.

Depois de cada execução, atualize a página (ou dê `git pull`) antes de editar de novo,
porque a Action faz commits no repositório.
