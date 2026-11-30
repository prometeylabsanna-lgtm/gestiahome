# Тексти й назви каталогу. Описи — дослівна копія розділу «1. Фінальні тексти»
# gestia_texts_final_2026-11-30.md без службових рядків. Назви доповнень — з
# gestia_addons_names_2026-11-30.md. Назви колекцій EN/FR без слова Collection і без « ».
# У rich-описах U+00A0 save канонізує в &nbsp; (на вітрині це нерозривний пробіл).

BAROKO_UK = 'Здавна в українських родинах Різдво починалося з особливих приготувань. Дім наповнювався не тільки ароматом хвої та святкових страв, а й ароматом зрілого колосся. Почесне місце на столі займав Дідух — символ памʼяті про предків, добробуту та єдності роду.\n\nКолекція «Українське бароко» відроджує традиційне українське святкування Різдва за часів козацької доби та переосмислює його в сучасному мистецтві сервірування.'

BAROKO_EN = 'For centuries, Christmas in Ukrainian homes began with special preparations. The air was filled not only with the fragrance of evergreen branches and festive dishes, but also with the scent of golden wheat. The Didukh, a traditional sheaf of wheat symbolising ancestral remembrance, prosperity and family unity, held a place of honour at the festive table.\nThe Ukrainian Baroque Collection revives the Christmas traditions of Ukraine’s Cossack era, reinterpreting them through the contemporary art of table styling.'

BAROKO_FR = 'Depuis des siècles, Noël dans les foyers ukrainiens commence par des préparatifs empreints de traditions. La maison s’imprègne non seulement du parfum des branches de sapin et des mets de fête, mais aussi de celui des épis de blé dorés. Le Didoukh, une gerbe de blé traditionnelle, symbole de la mémoire des ancêtres, de la prospérité et de l’unité familiale, occupe une place d’honneur sur la table de fête.\nLa collection «\xa0Baroque ukrainien\xa0» fait revivre les traditions de Noël ukrainiennes de l’époque cosaque et les réinterprète à travers une vision contemporaine de l’art de la table.'

STARYI_UK = 'Памʼятаєте, як у дитинстві у бабусиній шафі стояв кришталевий сервіз? Він здавався настільки вишуканим, що його ставили на стіл виключно на свята. А то й взагалі він десятиріччями збирав пил у серванті, наче безцінний ювелірний експонат. Настав час його дістати… Або інтерпретувати…'

STARYI_EN = 'Do you remember the crystal glassware that sat in your grandmother’s cabinet when you were a child? It seemed so exquisite that it was reserved exclusively for special occasions. Sometimes, it spent decades gathering dust behind glass doors, like a priceless piece of jewellery on display.\nPerhaps it’s time to bring it back to the table… Or to reimagine it…'

STARYI_FR = 'Vous souvenez-vous de ce service en cristal qui trônait dans le buffet de votre grand-mère lorsque vous étiez enfant\xa0? Il semblait si raffiné qu’on ne le sortait que pour les grandes occasions. Parfois même, il prenait la poussière pendant des décennies derrière les portes vitrées, tel un précieux joyau de collection…\nIl est peut-être temps de le ressortir… Ou de le réinterpréter…'

TARTAN_UK = 'Колекція натхненна естетикою європейського Різдва, де вишуканість передається не лише через речі, а й через смак, знання та виховання.\nБлагородні відтінки бордо та класична клітинка створюють святкове сервірування, сповнене стриманої розкоші й домашнього тепла.'

TARTAN_EN = 'The collection draws inspiration from the aesthetics of a European Christmas, where refinement is expressed not merely through possessions, but through taste, culture and upbringing.\nRich burgundy tones and classic tartan create a festive tablescape that embodies understated luxury and the warmth of home.'

TARTAN_FR = 'La collection s’inspire de l’esthétique du Noël européen, où le raffinement s’exprime non seulement à travers les objets, mais aussi à travers le goût, la culture et le savoir-vivre.\nLes nuances nobles de bordeaux et le motif tartan intemporel composent une table de fête empreinte de luxe discret et de chaleur familiale.'

AROMAT_UK = 'Чи пригадуєш ти дитяче тремтіння, коли батьки приносили новорічну ялинку додому? Ще холодну, з морозу, трохи засніжену, з ароматом хвої, який за лічені хвилини наповнював увесь дім. Це було справжнє диво!\nУ колекції «Аромат хвої» ми поєднали різні види живої хвої — від місцевої сосни до справжньої ексклюзивної араукарії з Австралії. Натуральні фактури та стримані відтінки, щоб створити сервірування, у якому немає нічого зайвого. Лише природна гармонія та аромат зимового лісу з твого дитинства…'

AROMAT_EN = 'Do you remember that childhood excitement when your parents brought home the Christmas tree? Still cold from the winter frost and lightly dusted with snow, it filled the entire house with its fresh evergreen fragrance within moments. It was pure magic!\nIn the “Scent of Pine Needles” collection, we have brought together a variety of fresh evergreens — from familiar local pine to the rare and exquisite Australian araucaria. Natural textures and understated hues come together to create a tablescape where nothing is superfluous.\nOnly the harmony of nature and the fragrance of the winter forest from your childhood…'

AROMAT_FR = 'Te souviens-tu de ce frisson d’enfance lorsque tes parents rapportaient le sapin de Noël à la maison\xa0? Encore glacé par le froid de l’hiver, légèrement poudré de neige, il diffusait en quelques instants son parfum de résine dans toute la maison. C’était un véritable enchantement\xa0!\nDans la collection «\xa0Parfum d’aiguilles de pin\xa0», nous avons réuni différentes essences de conifères frais — du pin local, si familier, au rare et précieux araucaria d’Australie. Les textures naturelles et les nuances sobres se mêlent pour composer une table où rien n’est superflu.\nRien que l’harmonie de la nature et le parfum de la forêt hivernale de ton enfance…'

COMING_SOON_LABEL = 'Coming soon…'

COMING_SOON_FR = 'Bientôt disponible…'


def coming_soon_label(language=None):
    """Підпис замість ціни: UA/EN однакові, FR — з фінального тексту."""
    from django.utils.translation import get_language

    lang = (language or get_language() or "uk").split("-")[0]
    if lang == "fr":
        return COMING_SOON_FR
    return COMING_SOON_LABEL


HIDDEN_CATEGORY_SLUG = "kolektsiini-dodatky"
BOXES_CATEGORY_SLUG = "svyatkovi-boksy"
ACCESSORIES_CATEGORY_SLUG = "stolovi-aksesuary"
CATEGORY_SLUG = BOXES_CATEGORY_SLUG
STOREFRONT_CATEGORIES = (
    {
        "slug": BOXES_CATEGORY_SLUG,
        "name_uk": "Святкові бокси",
        "name_en": "Festive boxes",
        "name_fr": "Coffrets de fête",
        "parent": None,
        "sort": 1,
        "is_active": True,
    },
    {
        "slug": ACCESSORIES_CATEGORY_SLUG,
        "name_uk": "Столові аксесуари",
        "name_en": "Table accessories",
        "name_fr": "Accessoires de table",
        "parent": None,
        "sort": 2,
        "is_active": True,
    },
    {
        "slug": "pidsvichnyky",
        "name_uk": "Підсвічники",
        "name_en": "Candle holders",
        "name_fr": "Bougeoirs",
        "parent": ACCESSORIES_CATEGORY_SLUG,
        "sort": 1,
        "is_active": True,
    },
    {
        "slug": "servetky",
        "name_uk": "Серветки",
        "name_en": "Napkins",
        "name_fr": "Serviettes",
        "parent": ACCESSORIES_CATEGORY_SLUG,
        "sort": 2,
        "is_active": True,
    },
    {
        "slug": "kiltsia",
        "name_uk": "Кільця для серветок",
        "name_en": "Napkin rings",
        "name_fr": "Ronds de serviette",
        "parent": ACCESSORIES_CATEGORY_SLUG,
        "sort": 3,
        "is_active": True,
    },
)
ADDON_CATEGORY_SLUG = {
    "ADD-DIDUKH": HIDDEN_CATEGORY_SLUG,
    "ADD-HOLDERS": "pidsvichnyky",
    "ADD-HOLDERS-2": "pidsvichnyky",
    "ADD-HOLDERS-EXTRA": "pidsvichnyky",
    "ADD-NAPKIN": "servetky",
    "ADD-NAPKIN-PLAID": "servetky",
    "ADD-RINGS": "kiltsia",
    "ADD-RINGS-GOLD": "kiltsia",
}
STOCK_QTY = 99
CARD_LABEL = ("Колекція", "Collection", "Collection")
MENU_GROUP_UK = "Святкові бокси"
SEO_FIELDS = (
    "seo_title_uk",
    "seo_title_en",
    "seo_title_fr",
    "seo_description_uk",
    "seo_description_en",
    "seo_description_fr",
)

ADDONS = (
    {
        "sku": 'ADD-DIDUKH',
        "slug": 'didukh-z-pshenytsi',
        "name_uk": 'Дідух з пшениці',
        "name_en": 'Wheat Didukh',
        "name_fr": 'Didoukh en blé',
        "price_uah": '850.00',
        "price_eur": '17.00',
    },
    {
        "sku": 'ADD-HOLDERS-EXTRA',
        "slug": 'addon-pidsvichnyky-extra',
        "name_uk": 'Набір з 2 додаткових підсвічників з покутської кераміки, 2 свічок і 2 кручених купок рафії',
        "name_en": 'Set of 2 Pokuttia Ceramic Candle Holders, 2 Candles and 2 Twisted Raffia Bundles',
        "name_fr": 'Lot de 2 bougeoirs en céramique de Pokouttia, 2 bougies et 2 torsades de raphia',
        "price_uah": '1500.00',
        "price_eur": '30.00',
    },
    {
        "sku": 'ADD-NAPKIN',
        "slug": 'addon-llyani-servetky',
        "name_uk": 'Серветки коричневі 35 см, 4 шт.',
        "name_en": 'Brown Napkins 35 cm, Set of 4',
        "name_fr": 'Serviettes marron 35 cm, lot de 4',
        "price_uah": '600.00',
        "price_eur": '13.00',
    },
    {
        "sku": 'ADD-HOLDERS-2',
        "slug": 'addon-pidsvichnyky-2',
        "name_uk": '2 скляні підсвічники та 2 свічки',
        "name_en": '2 Glass Candle Holders and 2 Candles',
        "name_fr": '2 bougeoirs en verre et 2 bougies',
        "price_uah": '700.00',
        "price_eur": '15.00',
    },
    {
        "sku": 'ADD-RINGS',
        "slug": 'addon-kiltsia',
        "name_uk": 'Кільця для серветок, 4 шт.',
        "name_en": 'Napkin Rings, Set of 4',
        "name_fr": 'Ronds de serviette, lot de 4',
        "price_uah": '600.00',
        "price_eur": '13.00',
    },
    {
        "sku": 'ADD-NAPKIN-PLAID',
        "slug": 'addon-servetky-klitynka',
        "name_uk": 'Серветки в клітину, 4 шт.',
        "name_en": 'Checked Napkins, Set of 4',
        "name_fr": 'Serviettes à carreaux, lot de 4',
        "price_uah": '700.00',
        "price_eur": '16.00',
    },
    {
        "sku": 'ADD-RINGS-GOLD',
        "slug": 'kiltsia-zoloti',
        "name_uk": 'Кільця золоті, 4 шт.',
        "name_en": 'Gold Napkin Rings, Set of 4',
        "name_fr": 'Ronds de serviette dorés, lot de 4',
        "price_uah": '600.00',
        "price_eur": '13.00',
    },
    {
        "sku": 'ADD-HOLDERS',
        "slug": 'addon-pidsvichnyky',
        "name_uk": '2 металеві підсвічники та 2 свічки',
        "name_en": '2 Metal Candle Holders and 2 Candles',
        "name_fr": '2 bougeoirs en métal et 2 bougies',
        "price_uah": '1500.00',
        "price_eur": '30.00',
    },
)

BOXES = (
    {
        "sku": 'COL-BAROKO',
        "slug": 'ukrainske-baroko',
        "legacy_skus": ('COL-BOROKKO',),
        "legacy_slugs": ('ukrainske-borokko',),
        "name_uk": 'Українське бароко',
        "name_en": 'Ukrainian Baroque',
        "name_fr": 'Baroque ukrainien',
        "price_uah": '4999.00',
        "price_eur": '100.00',
        "sort": 1,
        "is_popular": True,
        "is_coming_soon": False,
        "clear_collection_images": False,
        "text_uk": BAROKO_UK,
        "text_en": BAROKO_EN,
        "text_fr": BAROKO_FR,
        "addons": ('ADD-DIDUKH', 'ADD-HOLDERS-EXTRA', 'ADD-NAPKIN'),
    },
    {
        "sku": 'COL-STARYI-SERVIS',
        "slug": 'staryi-babusyn-servis',
        "name_uk": 'Старий бабусин сервіз',
        "name_en": 'Grandmother’s Old Tableware',
        "name_fr": 'Vieux service de grand-mère',
        "price_uah": '3999.00',
        "price_eur": '80.00',
        "sort": 2,
        "is_popular": True,
        "is_coming_soon": False,
        "clear_collection_images": False,
        "text_uk": STARYI_UK,
        "text_en": STARYI_EN,
        "text_fr": STARYI_FR,
        "addons": ('ADD-HOLDERS-2', 'ADD-RINGS'),
    },
    {
        "sku": 'COL-TARTAN',
        "slug": 'tartan',
        "name_uk": 'Тартан',
        "name_en": 'Tartan',
        "name_fr": 'Tartan',
        "price_uah": '5800.00',
        "price_eur": '120.00',
        "sort": 3,
        "is_popular": True,
        "is_coming_soon": False,
        "clear_collection_images": False,
        "text_uk": TARTAN_UK,
        "text_en": TARTAN_EN,
        "text_fr": TARTAN_FR,
        "addons": ('ADD-NAPKIN-PLAID', 'ADD-RINGS-GOLD'),
    },
    {
        "sku": 'COL-AROMAT-KHVOI',
        "slug": 'aromat-khvoi',
        "name_uk": 'Аромат хвої',
        "name_en": 'Scent of Pine Needles',
        "name_fr": 'Parfum d’aiguilles de pin',
        "price_uah": '6800.00',
        "price_eur": '140.00',
        "sort": 4,
        "is_popular": True,
        "is_coming_soon": False,
        "clear_collection_images": False,
        "text_uk": AROMAT_UK,
        "text_en": AROMAT_EN,
        "text_fr": AROMAT_FR,
        "addons": ('ADD-HOLDERS', 'ADD-NAPKIN', 'ADD-RINGS-GOLD'),
    },
    {
        "sku": 'COL-DYTYNSTVO',
        "slug": 'dytynstvo',
        "name_uk": 'Дитинство',
        "name_en": 'Childhood',
        "name_fr": 'Enfance',
        "price_uah": None,
        "price_eur": None,
        "sort": 5,
        "is_popular": False,
        "is_coming_soon": True,
        "clear_collection_images": False,
        "text_uk": COMING_SOON_LABEL,
        "text_en": COMING_SOON_LABEL,
        "text_fr": COMING_SOON_FR,
        "addons": (),
    },
)

BOX_SKUS = tuple(box["sku"] for box in BOXES)
ADDON_SKUS = tuple(row["sku"] for row in ADDONS)
KEEP_SKUS = BOX_SKUS + ADDON_SKUS
