"""Offline test data: small, hand-written stand-ins for Wikipedia articles and web pages.

They are written in the style of real sources so the parsing and ranking code
sees realistic text, but the tests never need the internet.
"""

ARTICLES: dict[str, tuple[list[str], bool]] = {
    "Eiffel Tower": ([
        "The Eiffel Tower is a wrought-iron lattice tower on the Champ de Mars in Paris, France. "
        "It is named after the engineer Gustave Eiffel, whose company designed and built the tower "
        "from 1887 to 1889.",
        "Locally nicknamed \"La dame de fer\" (French for \"Iron Lady\"), it was constructed as the "
        "centrepiece of the 1889 World's Fair. The tower is 330 metres (1,083 ft) tall, about the same "
        "height as an 81-storey building, and is the tallest structure in Paris.",
        "The tower received 5,889,000 visitors in 2022. It has three levels for visitors, with "
        "restaurants on the first and second levels.",
        "History",
        "The design of the Eiffel Tower is attributed to Maurice Koechlin and Emile Nouguier, two senior "
        "engineers working for the Compagnie des Etablissements Eiffel.",
        "See also",
        "List of tallest towers in the world.",
    ], False),
    "France": ([
        "France, officially the French Republic, is a country located primarily in Western Europe. "
        "Its capital, largest city and main cultural and economic centre is Paris.",
        "France has a population of about 68.4 million people as of 2024. It is a unitary semi-presidential "
        "republic.",
        "The President of France is the head of state. Emmanuel Macron has been the President of France since 2017.",
    ], False),
    "Germany": ([
        "Germany, officially the Federal Republic of Germany, is a country in Central Europe. Its capital "
        "and largest city is Berlin.",
        "Germany has a population of about 84.5 million people, making it the most populous member state "
        "of the European Union.",
    ], False),
    "Tesla, Inc.": ([
        "Tesla, Inc. is an American multinational automotive and clean energy company headquartered in "
        "Austin, Texas.",
        "Tesla was founded in July 2003 by Martin Eberhard and Marc Tarpenning as Tesla Motors. Elon Musk "
        "joined as chairman in 2004 after leading the first funding round.",
        "The company makes electric cars, battery energy storage and solar panels.",
    ], False),
    "Martin Eberhard": ([
        "Martin Eberhard is an American engineer and entrepreneur who co-founded Tesla, Inc. with Marc "
        "Tarpenning in 2003. He was born on 15 March 1960 in Berkeley, California.",
        "Eberhard served as the first chief executive officer of Tesla until 2007.",
    ], False),
    "Ada Lovelace": ([
        "Augusta Ada King, Countess of Lovelace (born Byron; 10 December 1815 - 27 November 1852), was an "
        "English mathematician and writer chiefly known for her work on Charles Babbage's proposed "
        "mechanical general-purpose computer, the Analytical Engine.",
        "She was the first to recognise that the machine had applications beyond pure calculation. "
        "She is often regarded as the first computer programmer.",
    ], False),
    "Mercury": ([
        "Mercury may refer to: Mercury (planet), the planet closest to the Sun. Mercury (element), a "
        "chemical element with symbol Hg.",
    ], True),
    "Mercury (planet)": ([
        "Mercury is the first planet from the Sun and the smallest in the Solar System. It is a rocky "
        "planet with a trace atmosphere.",
        "Mercury orbits the Sun at an average distance of about 58 million kilometres (36 million miles). "
        "A year on Mercury lasts 88 Earth days.",
        "Mercury has no natural satellites.",
    ], False),
    "Mercury (element)": ([
        "Mercury is a chemical element with the symbol Hg and atomic number 80. It is commonly known as "
        "quicksilver.",
        "Mercury is the only metallic element that is liquid at standard temperature and pressure.",
    ], False),
    "Photosynthesis": ([
        "Photosynthesis is a biological process used by plants, algae and some bacteria to convert light "
        "energy into chemical energy stored in sugars. The process uses carbon dioxide and water and "
        "releases oxygen as a by-product.",
        "Most photosynthesis takes place in the chloroplasts of leaf cells, which contain the green "
        "pigment chlorophyll.",
    ], False),
    "Black hole": ([
        "A black hole is a region of spacetime where gravity is so strong that nothing, not even light, "
        "can escape it. The boundary of no escape is called the event horizon.",
        "Black holes form when very massive stars collapse at the end of their life cycle.",
    ], False),
    "Sun": ([
        "The Sun is the star at the centre of the Solar System. The Sun is a G-type main-sequence star "
        "that makes up about 99.86% of the mass of the Solar System.",
        "The Sun has a diameter of about 1.39 million kilometres, or 109 times that of Earth.",
        "Fusing four free protons into a single alpha particle releases around 0.7% of the fused mass "
        "as energy, so the Sun releases energy at the mass–energy conversion rate of 4.26 billion kg/s "
        "(which requires 600 billion kg of hydrogen), for 384.6 yottawatts.",
    ], False),
    "Solar mass": ([
        "The solar mass (M☉) is a frequently used unit of mass in astronomy, equal to approximately "
        "2×1030 kg (2 nonillion kilograms in US short scale). It is approximately equal to the mass "
        "of the Sun.",
    ], False),
    "Moon": ([
        "The Moon is Earth's only natural satellite. It orbits at an average distance of 384,400 km "
        "(238,900 mi), about 30 times the diameter of Earth.",
        "The Moon has a mass of about 7.342×1022 kg, about 1.2% of the mass of Earth.",
    ], False),
    "Mars": ([
        "Mars is the fourth planet from the Sun. It is a terrestrial planet with a thin atmosphere.",
        "Mars has two small natural satellites, Phobos and Deimos, which are thought to be captured asteroids.",
    ], False),
}

# Extra spellings that Wikipedia would redirect to an article.
REDIRECTS = {
    "tesla": "Tesla, Inc.",
    "black holes": "Black hole",
    "a black hole": "Black hole",
    "eiffel tower": "Eiffel Tower",
    "mass of the sun": "Solar mass",      # Wikipedia search ranks "Solar mass" first
}

WEB_RESULTS: dict[str, list[tuple[str, str, str]]] = {
    "eiffel tower": [
        ("The Eiffel Tower - official website", "https://www.toureiffel.paris/en/the-monument",
         "The Eiffel Tower was built from 1887 to 1889 by Gustave Eiffel's company."),
        ("Eiffel Tower facts", "https://example-facts.com/eiffel",
         "Fun facts about the tower, the most visited paid monument in the world."),
    ],
    "tesla": [
        ("Tesla history", "https://example-cars.com/tesla-history",
         "Tesla Motors was founded in 2003 by engineers Martin Eberhard and Marc Tarpenning."),
    ],
    "big ben": [
        ("Big Ben - UK Parliament", "https://www.parliament.uk/bigben",
         "The Elizabeth Tower, often called Big Ben, is 96 metres tall and was completed in 1859."),
    ],
}

PAGES: dict[str, str] = {
    "https://www.toureiffel.paris/en/the-monument": """
<html><head><title>The Eiffel Tower | Official site</title></head>
<body>
  <nav class="main-menu"><a href="/">Home</a> <a href="/tickets">Buy tickets now and skip the line today</a></nav>
  <div class="cookie-banner"><p>We use cookies to improve your experience on our website, accept them?</p></div>
  <main>
    <h1>The monument</h1>
    <p>The Eiffel Tower was built for the 1889 World's Fair, which marked the centenary of the French Revolution.
       Construction took two years, two months and five days, from 1887 to 1889.</p>
    <p>At 330 metres, the tower was the tallest man-made structure in the world until 1930.</p>
    <aside class="related"><p>Related: visit the tower at night for the sparkling light show every hour.</p></aside>
  </main>
  <footer><p>All rights reserved. Societe d'Exploitation de la Tour Eiffel 2024.</p></footer>
</body></html>""",
    "https://example-facts.com/eiffel": """
<html><head><title>Eiffel Tower facts</title></head><body>
<article><p>The Eiffel Tower receives millions of visitors every year and is repainted every seven years.</p>
<p>Gustave Eiffel also designed the internal frame of the Statue of Liberty in New York.</p></article>
</body></html>""",
    "https://example-cars.com/tesla-history": """
<html><head><title>A short history of Tesla</title></head><body>
<div id="sidebar"><p>Subscribe to our newsletter for the latest car news every week!</p></div>
<article>
<p>Tesla Motors was incorporated in July 2003 by Martin Eberhard and Marc Tarpenning, two engineers from Silicon Valley.</p>
<p>The company's first car, the Roadster, was released in 2008.</p>
</article></body></html>""",
    "https://www.parliament.uk/bigben": """
<html><head><title>Big Ben</title></head><body><main>
<p>The Elizabeth Tower, commonly known as Big Ben, stands at the north end of the Palace of Westminster in London.</p>
<p>The tower is 96 metres (316 ft) tall and was completed in 1859.</p>
</main></body></html>""",
}
