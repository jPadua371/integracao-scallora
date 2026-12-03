from __future__ import annotations

NATIVE_TEMPLATES = {
"cozinha": [
("Achado para sua cozinha", "🍳 Novo achado pra sua cozinha!\n{product}\n{price_line}\n{promotion_line}\n🛒 {link}"),
("Oferta de cozinha", "🥘 Olha essa oferta para a cozinha!\n{product}\n{price_line}\n{promotion_line}\n🔗 {link}"),
("Dica para cozinhar", "👩‍🍳 Uma dica boa para sua cozinha:\n{product}\n{price_line}\n{promotion_line}\n👉 {link}"),
("Encontrado na cozinha", "✨ Encontramos esse item para a cozinha!\n{product}\n{price_line}\n{promotion_line}\n🛍️ {link}"),
("Novidade de cozinha", "🔥 Novidade para facilitar sua cozinha!\n{product}\n{price_line}\n{promotion_line}\n🔎 {link}"),
],
"banheiro": [
("Achado para seu banheiro", "🛁 Novo achado pro seu banheiro!\n{product}\n{price_line}\n{promotion_line}\n🛒 {link}"),
("Oferta para banheiro", "🚿 Olha essa oferta para o banheiro!\n{product}\n{price_line}\n{promotion_line}\n🔗 {link}"),
("Dica para banheiro", "✨ Uma descoberta para seu banheiro:\n{product}\n{price_line}\n{promotion_line}\n👉 {link}"),
("Achado útil", "🧼 Achado útil para o dia a dia!\n{product}\n{price_line}\n{promotion_line}\n🛍️ {link}"),
("Novidade de banheiro", "🔥 Oferta nova para o banheiro!\n{product}\n{price_line}\n{promotion_line}\n🔎 {link}"),
],
"sala": [
("Achado para sua sala", "🛋️ Novo achado pra sua sala!\n{product}\n{price_line}\n{promotion_line}\n🛒 {link}"),
("Oferta para sala", "✨ Olha o que encontramos para sua sala!\n{product}\n{price_line}\n{promotion_line}\n🔗 {link}"),
("Decoração e conforto", "🏡 Mais conforto para sua sala:\n{product}\n{price_line}\n{promotion_line}\n👉 {link}"),
("Achado para sua casa", "😍 Esse achado combina com sua sala!\n{product}\n{price_line}\n{promotion_line}\n🛍️ {link}"),
("Novidade para sala", "🔥 Uma novidade para renovar sua sala!\n{product}\n{price_line}\n{promotion_line}\n🔎 {link}"),
],
"quarto": [
("Achado para seu quarto", "🛏️ Novo achado pro seu quarto!\n{product}\n{price_line}\n{promotion_line}\n🛒 {link}"),
("Oferta para quarto", "🌙 Olha essa oferta para deixar seu quarto melhor!\n{product}\n{price_line}\n{promotion_line}\n🔗 {link}"),
("Conforto no quarto", "💤 Mais conforto para seu quarto:\n{product}\n{price_line}\n{promotion_line}\n👉 {link}"),
("Achado para descansar", "✨ Um achado para seu cantinho!\n{product}\n{price_line}\n{promotion_line}\n🛍️ {link}"),
("Novidade de quarto", "🔥 Novidade para o quarto!\n{product}\n{price_line}\n{promotion_line}\n🔎 {link}"),
],
"garagem": [
("Achado para garagem", "🚗 Novo achado pra sua garagem!\n{product}\n{price_line}\n{promotion_line}\n🛒 {link}"),
("Ferramenta em oferta", "🧰 Olha essa oferta para sua garagem!\n{product}\n{price_line}\n{promotion_line}\n🔗 {link}"),
("Dica de manutenção", "🔧 Um achado útil para manutenção:\n{product}\n{price_line}\n{promotion_line}\n👉 {link}"),
("Achado para oficina", "⚙️ Pode ser útil na sua oficina!\n{product}\n{price_line}\n{promotion_line}\n🛍️ {link}"),
("Novidade de garagem", "🔥 Oferta nova para garagem e ferramentas!\n{product}\n{price_line}\n{promotion_line}\n🔎 {link}"),
],
"quintal": [
("Achado para quintal", "🌿 Novo achado pro seu quintal!\n{product}\n{price_line}\n{promotion_line}\n🛒 {link}"),
("Oferta para jardim", "🌻 Olha essa oferta para jardim e quintal!\n{product}\n{price_line}\n{promotion_line}\n🔗 {link}"),
("Cuidando do quintal", "🪴 Um achado para cuidar do seu espaço:\n{product}\n{price_line}\n{promotion_line}\n👉 {link}"),
("Área externa", "☀️ Ideia boa para sua área externa!\n{product}\n{price_line}\n{promotion_line}\n🛍️ {link}"),
("Novidade para jardim", "🔥 Novidade para jardim e quintal!\n{product}\n{price_line}\n{promotion_line}\n🔎 {link}"),
],
"acessorios": [
("Achado de acessórios", "✨ Novo achado pra você!\n{product}\n{price_line}\n{promotion_line}\n🛒 {link}"),
("Acessório em oferta", "😍 Olha esse acessório em oferta!\n{product}\n{price_line}\n{promotion_line}\n🔗 {link}"),
("Achado para o dia a dia", "💡 Um achado para completar seu dia a dia:\n{product}\n{price_line}\n{promotion_line}\n👉 {link}"),
("Novidade para você", "🔥 Encontramos uma novidade!\n{product}\n{price_line}\n{promotion_line}\n🛍️ {link}"),
("Dica de compra", "🔎 Vale conferir este achado!\n{product}\n{price_line}\n{promotion_line}\n{link}"),
],
"roupas": [
("Achado de moda", "👕 Novo achado pra renovar o visual!\n{product}\n{price_line}\n{promotion_line}\n🛒 {link}"),
("Look em oferta", "👗 Olha essa oferta de moda!\n{product}\n{price_line}\n{promotion_line}\n🔗 {link}"),
("Novidade no guarda-roupa", "🧥 Uma novidade para seu guarda-roupa:\n{product}\n{price_line}\n{promotion_line}\n👉 {link}"),
("Achado fashion", "✨ Encontramos esse achado fashion!\n{product}\n{price_line}\n{promotion_line}\n🛍️ {link}"),
("Oferta de roupas", "🔥 Oferta nova para seu estilo!\n{product}\n{price_line}\n{promotion_line}\n🔎 {link}"),
],
}
