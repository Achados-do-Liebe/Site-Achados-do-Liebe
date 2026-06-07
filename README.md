# Achados do Liebe — API Flask

Backend do site de afiliados Shopee/Shein com rastreamento de cliques.

## Instalação

```bash
pip install -r requirements.txt
python app.py
```

A API roda em `http://localhost:5000`.

---

## Como funciona o redirecionamento de afiliado

Quando o usuário clica em "Ver na Shopee" ou "Ver na Shein" no site:

1. O frontend chama `GET /go/<product_id>`
2. A API registra o clique em `clicks.json` e `analytics.json`
3. Incrementa o contador de cliques do produto
4. Redireciona (302) para o link de afiliado com a tag configurada

---

## Rotas

### Produtos
| Método | Rota | Descrição |
|--------|------|-----------|
| GET | /products | Lista produtos (filtros: category, store, search, sort, page, per_page) |
| GET | /products/:id | Detalhe do produto |
| POST | /products | Cria produto |
| PUT | /products/:id | Atualiza produto |
| DELETE | /products/:id | Remove produto |

### Redirecionamento de Afiliado
| Método | Rota | Descrição |
|--------|------|-----------|
| GET | /go/:product_id | Registra clique e redireciona para o site da loja |
| GET | /go/:product_id/url | Retorna a URL de afiliado sem redirecionar |

### Categorias
| Método | Rota | Descrição |
|--------|------|-----------|
| GET | /categories | Lista categorias |
| GET | /categories/:id | Detalhe da categoria |
| POST | /categories | Cria categoria |
| PUT | /categories/:id | Atualiza categoria |
| DELETE | /categories/:id | Remove categoria |

### Banners
| Método | Rota | Descrição |
|--------|------|-----------|
| GET | /banners | Lista banners (query: active=true) |
| GET | /banners/:id | Detalhe do banner |
| POST | /banners | Cria banner |
| PUT | /banners/:id | Atualiza banner |
| DELETE | /banners/:id | Remove banner |

### Viral & Trending
| Método | Rota | Descrição |
|--------|------|-----------|
| GET | /viral | Lista produtos virais com dados completos |
| POST | /viral | Adiciona produto aos virais |
| DELETE | /viral/:id | Remove dos virais |
| GET | /trending | Lista produtos em alta com dados completos |
| POST | /trending | Adiciona produto ao trending |
| DELETE | /trending/:id | Remove do trending |

### Analytics & Clicks
| Método | Rota | Descrição |
|--------|------|-----------|
| GET | /analytics | Histórico por dia (query: start, end) |
| GET | /analytics/summary | Resumo geral: top produtos, cliques por loja |
| GET | /clicks | Histórico de cliques (query: product_id, store, page) |

### Lojas
| Método | Rota | Descrição |
|--------|------|-----------|
| GET | /stores | Lista lojas |
| GET | /stores/:id | Detalhe da loja |
| POST | /stores | Cria loja |
| PUT | /stores/:id | Atualiza loja |
| DELETE | /stores/:id | Remove loja |

### Favoritos
| Método | Rota | Descrição |
|--------|------|-----------|
| GET | /favorites?user_id=X | Produtos favoritos do usuário |
| POST | /favorites | Adiciona favorito |
| DELETE | /favorites/:id | Remove favorito |

### Usuários
| Método | Rota | Descrição |
|--------|------|-----------|
| GET | /users | Lista usuários (sem senha) |
| GET | /users/:id | Detalhe do usuário |
| POST | /users | Cadastra usuário |
| PUT | /users/:id | Atualiza usuário |
| DELETE | /users/:id | Remove usuário |

### Admins
| Método | Rota | Descrição |
|--------|------|-----------|
| GET | /admins | Lista admins (sem senha/token) |
| POST | /admins | Cria admin |
| DELETE | /admins/:id | Remove admin |

### Settings
| Método | Rota | Descrição |
|--------|------|-----------|
| GET | /settings | Configurações do site |
| PUT | /settings | Atualiza configurações |

---

## Campos editáveis em /settings
- `site_name`, `site_description`
- `affiliate_tag` — tag geral de afiliado
- `shopee_affiliate_tag`, `shein_affiliate_tag` — tags por loja
- `contact_email`, `social_links`
- `mascot_name`, `theme_color`
- `banner_autoplay`, `products_per_page`

---

## Estrutura de arquivos
```
achados-do-liebe-api/
├── app.py
├── requirements.txt
└── data/
    ├── products.json
    ├── categories.json
    ├── banners.json
    ├── viral.json
    ├── trending.json
    ├── analytics.json
    ├── clicks.json
    ├── admins.json
    ├── users.json
    ├── favorites.json
    ├── stores.json
    └── settings.json
```
