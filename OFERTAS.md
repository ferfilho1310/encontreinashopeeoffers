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

## 3. Push automático de novidades

Depois de publicar, a Action compara o `offers.json` e o `cupons.json` com os de antes
do push. Se entrou oferta ou cupom novo, ela manda **um** push para o tópico
`novidades`, que o app assina ao abrir:

- 1 oferta nova: nome, preço e foto do produto; tocar abre a oferta;
- várias ofertas ou cupons: um resumo, por exemplo "🔥 15 novos achadinhos chegaram!".

Para publicar sem avisar ninguém, ponha `[sem push]` na mensagem do commit.

### Configuração (uma vez só)

1. No [console do Firebase](https://console.firebase.google.com/), abra o projeto do app →
   engrenagem → **Configurações do projeto** → **Contas de serviço** →
   **Gerar nova chave privada**. Baixa um arquivo `.json`.
2. Neste repositório, vá em **Settings → Secrets and variables → Actions → New repository secret**,
   nome `FIREBASE_SERVICE_ACCOUNT`, e cole **o conteúdo inteiro** do arquivo.
3. Apague o arquivo do computador depois. Nunca o coloque no repositório nem em conversas.

Sem o segredo, a Action só mostra no log o push que mandaria.
Só recebem o push as versões do app que assinam o tópico (a partir da 13.1).

## 4. Conferência diária de preços

A Action **Conferir preços** (`.github/workflows/conferir-precos.yml`) roda todo dia por
volta das 6h20 (Brasília), consulta a API da Shopee e atualiza o `offerPrice` do que mudou,
sem mandar push. Mudanças acima do dobro ou abaixo da metade não são aplicadas: aparecem no
resumo da execução para você conferir. Usa os mesmos segredos `SHOPEE_APP_ID` e
`SHOPEE_APP_SECRET` da seção 1; sem eles, não faz nada.
