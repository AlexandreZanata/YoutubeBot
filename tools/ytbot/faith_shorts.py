"""Vertical religious Shorts with one generated background image per short."""

from __future__ import annotations

import json
import re
import tempfile
import time
from concurrent.futures import ThreadPoolExecutor
from contextlib import contextmanager
from datetime import date, datetime, time as dtime, timedelta
from pathlib import Path

from playwright.sync_api import sync_playwright

from . import account, assets, catalog, channels, chat, config, engine_fallback, gemini, logic, render, runtime, youtube
from .accounts_store import AccountStore
from .service_jobs import channel_lock

CHANNELS = {
    "reflection": {
        "upload": "reflection",
        "hours": (8, 12, 17, 21),
        "hashtags": "#shorts #faith #bible #prayer #hope #god",
        "tags": "faith, bible, prayer, hope, god, short, devotional, scripture",
        "topics": (
            "Hannah: When You Have No Words Left to Pray",
            "Elijah in the Cave: When the Storm Is Not God",
            "Peter's Nets: When Obedience Comes Before the Catch",
            "The Widow's Oil: When Little Is All You Have",
            "Joseph in Prison: When the Promise Feels Forgotten",
            "The Prodigal Son: When You Come Home With Nothing",
            "The Woman at the Well: When Someone Sees You Whole",
            "Paul's Thorn: When the Answer Is No",
            "The Friends Who Dug Through the Roof",
            "Stephen at the Stones: When Forgiveness Costs Everything",
            "The Centurion's Faith: When Authority Meets Trust",
            "Zacchaeus in the Tree: When You Need to See and Be Seen",
            "The Woman Who Touched His Hem: When Faith Acts Before Words",
            "Thomas After the Resurrection: When Doubt Becomes a Door",
            "The Ethiopian Eunuch: When a Stranger Opens the Book",
        'Ruth in the Harvest Field: When Loyalty Finds a Home',
        "Daniel in the Lions' Den: When Prayer Costs Safety",
        'Moses at the Reed Sea: When the Way Opens Behind You',
        'David in the Valley: When Courage Is Quiet',
        'The Good Samaritan: When Mercy Stops on the Road',
        'Esther Before the King: When Courage Must Speak',
        'Gideon and the Small Army: When God Makes It Smaller',
        'Abigail: When Wisdom Prevents a Fight',
        'Jacob at the Ford: When You Wrestle and Stay',
        'Three Friends in the Fire: When Faith Stands Firm',
        'Noah Builds in Dry Ground: When Obedience Looks Like Madness',
        'The Widow of Zarephath: When the Oil Does Not Run Out',
        'Mary and Martha: When Presence Matters More Than Service',
        'The Leper Who Came Back: Gratitude at the Feet of Jesus',
        'Nehemiah Rebuilds the Wall: When Work Is Prayer',
        'Deborah Under the Palm: When God Raises a Leader',
        "The Prodigal's Brother: When Grace Feels Unfair",
        ),
    },
    "zaflas": {
        "upload": "zaflas",
        "hours": (9, 18),
        "hashtags": "#zaflasagro #agricultura #agro #shorts #gestaorural",
        "tags": "Zaflas Agro, agricultura, agronegócio, gestão rural, solo, lavoura, pecuária",
        "topics": (
            "Por que a palhada protege o solo do sol?",
            "Como saber se o calcário reagiu no solo?",
            "O que a umidade do grão faz com o preço?",
            "Por que o bezerro desmama mais leve?",
            "Quando a pulverização perde eficiência?",
            "Por que o pH do solo muda depois da calagem?",
            "Como o milho responde ao nitrogênio em cobertura?",
            "O que a compactação do solo faz com a raiz?",
            "Quando o gado precisa de suplementação mineral?",
            "Por que a colheitadeira perde grãos na barra de corte?",
        'Por que a cana-de-açúcar acumula açúcar antes do corte?',
        'O que acontece quando o nitrogênio atrasa a maturação da soja?',
        'Quando vale a pena adubar a pastagem no inverno?',
        'Por que o café floresce tudo junto depois da chuva?',
        'Como o espaçamento entre linhas muda a produtividade do feijão?',
        'O que o teste de germinação diz antes da semeadura?',
        ),
    },
    "zanata": {
        "upload": "zanata",
        "hours": (9,),
        "hashtags": "#books #philosophy #psychology #summary #shorts",
        "tags": "book summary, philosophy, psychology, sociology, ideas, short",
        "topics": (
            "Why We Perform: Goffman and the Masks We Wear",
            "The Tyranny of the Should: Karen Horney on the Ideal Self",
            "Why a Scapegoat Unites a Crowd: René Girard",
            "The Banality of Evil: Arendt on Ordinary People",
            "The Denial of Death: Becker on Why We Build",
            "Why Good People Obey: Milgram and Authority",
            "The Elephant and the Rider: Haidt on Moral Intuition",
            "Flow: Csikszentmihalyi on the State of Absorption",
            "Man's Search for Meaning: Frankl in the Camp",
            "The Social Animal: How Groups Shape the Self",
            "The Crowd: Le Bon on How Groups Think",
            "Thinking, Fast and Slow: Kahneman on the Two Minds",
            "The Life of the Mind: Arendt on Thinking",
            "The Wisdom of Insecurity: Watts on Letting Go",
            "Escape from Freedom: Fromm on Why We Surrender",
        'The Art of Loving by Erich Fromm: Love as a Practice',
        'The Prophet by Kahlil Gibran: On Love and Sorrow',
        'Steppenwolf by Hermann Hesse: Two Souls in One Body',
        'The Stranger by Albert Camus: Living Without Appeal',
        'Walden by Thoreau: The Economy of Enough',
        ),
    },
    "whispers-from-heaven": {
        "upload": "youtube-2",
        "hours": (9, 21),
        "hashtags": "#shorts #faith #bible #prayer #hope #god",
        "tags": "faith, bible, prayer, hope, god, short, devotional, scripture",
        "topics": (
            "When the Night Feels Longer Than Your Faith",
            "The Shepherd Who Leaves the Ninety-Nine",
            "A Prayer You Whisper Is Still Heard",
            "The Peace That Does Not Depend on the Storm",
            "He Gathers the Weary, One by One",
            "When You Feel Forgotten, He Has Not Left",
            "The God Who Runs to Meet You",
            "A Lamp for the Darkest Room",
            "The Hands That Hold Tomorrow",
            "Rest for the Ones Who Carry Everyone",
            "When the Answer Comes Later Than You Hoped",
            "He Walks With You Through the Valley",
            "A Prayer for the Ones You Cannot Reach",
            "The Peace That Holds in the Waiting",
            "When Your Faith Is Small but Real",
        'The God Who Hears in the Hidden Valley',
        'When Your Hands Are Tired, Stay',
        'A Table Prepared in the Presence of Enemies',
        'The One Who Counts Your Tears',
        'When the Night Has No Answers Yet',
        ),
    },
    "fallem-prince": {
        "upload": "legacy",
        "hours": (21,),
        "hashtags": "#shorts #fantasy #darkfantasy #story #audiobook",
        "tags": "dark fantasy, story, audiobook, short, fiction, folklore",
        "topics": (
            "The Bell That Rings Only for the Dead",
            "A Knight Who Forgot His Own Name",
            "The Mirror in the Abandoned Chapel",
            "The Cartographer of a Forest That Moves",
            "The King Who Traded His Shadow",
            "The Last Lantern on the Northern Road",
            "A Debt Collected at Midnight",
            "The Castle That Remembers Its Guests",
            "The Smith Who Forged a Silence",
            "The Wolf at the Edge of the Feast",
        'The Ferryman Who Refused the Last Coin',
        'A Garden Where the Statues Speak at Dusk',
        'The Scribe Who Copied His Own Death Sentence',
        'The Road That Returns to the Same Village',
        'The Widow Who Kept the Lighthouse Lit for No Ship',
        ),
    },
    "infinite-random-worlds": {
        "upload": "infinite",
        "hours": (9,),
        "hashtags": "#shorts #scifi #story #worldbuilding #audiobook",
        "tags": "speculative fiction, science fiction, story, audiobook, short, worldbuilding",
        "topics": (
            "On a World of Endless Stairs, One City Learns to Climb",
            "The Ocean That Falls Upward",
            "A Library Where Books Age Instead of People",
            "The Last Rain on a Planet of Dust",
            "A City That Only Exists at Low Tide",
            "The Boy Who Delivers Messages Between Two Moons",
            "The Garden That Grows Memories",
            "The Train That Never Reaches the Station",
            "A World Where Night Lasts a Generation",
            "The Map That Redraws Itself Every Morning",
        'On a Planet Where Gravity Runs Sideways, a Farmer Builds Downward',
        'The City That Exchanges Names Every Spring',
        'A Desert Whale That Swims Through Sand',
        'The Moon Where Echoes Arrive Before Voices',
        'A Forest That Migrates One Tree at a Time',
        'On a World Where Echoes Become Weather, a Sailor Listens for Land',
        'The City Suspended Beneath a Waterfall',
        'A Moon Colony That Trades in Forgotten Dreams',
        'The Forest That Grows at Night Where Everyone Can See',
        'A River That Flows Uphill to the Sea of Glass',
        ),
    },
    "vocal-pages": {
        "upload": "vocal",
        "hours": (21,),
        "hashtags": "#shorts #essay #reflection #story #audiobook",
        "tags": "reflective essay, story, audiobook, short, psychology, humanity",
        "topics": (
            "The Chair Left Empty at Dinner",
            "What We Keep in the Drawer",
            "The Kindness We Do Not Remember",
            "A Stranger Who Knew Your Name",
            "The House That Feels Smaller",
            "Why We Tell the Same Story",
            "The Cost of Always Being Fine",
            "A Letter You Never Sent",
            "The Quiet After the Argument",
            "What the Hands Remember",
        'The Phone Number You Still Remember',
        'What We Inherited Without Asking',
        'The Friend Who Always Called First',
        'The Room Where You Grew Up',
        'The Meal You Cook When You Miss Someone',
        ),
    },
    "story-and-prayer": {
        "upload": "infinite",
        "hours": (12,),
        "hashtags": "#shorts #bible #prayer #faith #hope",
        "tags": "bible story, prayer, scripture, faith, hope, devotional, short",
        "topics": (
            "Hannah's Silent Prayer: When Words Give Out",
            "A Prayer for Mothers Who Are Still Waiting",
            "The God Who Hears the Quietest Prayer",
            "When You Have Nothing Left but a Prayer",
            "A Verse to Carry Into a Hard Morning",
            "The Prayer God Answered in Quiet",
            "When Waiting Feels Like Being Forgotten",
            "A Short Prayer for a Heavy Heart Tonight",
            "The Lamp Still Lit: A Prayer for Home",
            "When the Answer Comes Slowly, Stay",
        'When the Night Feels Too Long to Pray',
        'A Prayer for the Parent Who Feels Alone',
        'The Verse for When You Cannot Sleep',
        'When God Seems Silent, He Is Still Near',
        'A Prayer for a Child Who Has Wandered',
        'The Strength for One More Day',
        'When Your Heart Is Tired of Waiting',
        'A Quiet Prayer Before a Hard Decision',
        'The God Who Sees in Secret',
        'When Tears Are Your Only Prayer',
        ),
    },
    "midnight-tales": {
        "upload": "midnight",
        "hours": (9,),
        "interval_days": 2,
        "hashtags": "#shorts #sleepstory #fiction #bedtimestory #audiobook",
        "tags": "sleep story, fiction, audiobook, short, bedtime story, cozy",
        "topics": (
            "The Lamplighter Who Waited for One Last Window",
            "The Library That Returns Lost Things",
            "A Night Train to a Town Without a Name",
            "The Keeper of the Frozen Clock",
            "The Harbor Where Ships Arrive at Dawn",
            "The Inn at the Edge of the Snow",
            "The Gardener of the Moonlit Greenhouse",
            "The Postman of the Sleeping Village",
            "The Star That Only Appears in Winter",
            "The Door That Opens on Quiet Nights",
        'The Clockmaker Who Wound the Moon',
        'The Village That Sleeps Through the Storm',
        'The Baker Who Left a Lantern in the Window',
        'The Cat Who Guarded the Night Library',
        'The River Ferry That Sailed Only After Midnight',
        ),
    },
    "sepia-atlas": {
        "upload": "sepia",
        "hours": (9,),
        "interval_days": 2,
        "hashtags": "#shorts #history #archivalphotography #documentary #sepiaatlas",
        "tags": "history, documentary, archival photography, historical photos, short",
        "topics": (
            "The Photograph That Saved a Vanished Town",
            "What a 1900 Street Photograph Really Shows",
            "The Machine That Changed Every Kitchen",
            "A Lost Railway Station in One Frame",
            "The Faces of Ellis Island",
            "When Every City Had a Horse Market",
            "The Last Photograph of the General Store",
            "The Invention Nobody Remembers",
            "A Farm Family in 1895",
            "The Day the Electric Light Arrived",
        'The Steam Shovel That Carved the Panama Canal',
        'A Mining Town Photographed Before the Collapse',
        'When the Telegraph Wires Reached the Frontier',
        'The Last Steam Locomotive Leaving Town at Dawn',
        ),
    },
    "bathylora": {
        "upload": "bathylora",
        "hours": (21,),
        "interval_days": 2,
        "hashtags": "#shorts #deepsea #oceanexploration #marinebiology #bathylora",
        "tags": "deep sea, ocean exploration, marine biology, documentary, ocean science, short",
        "topics": (
            "The Bigfin Squid Filmed in the Deep Gulf of Mexico",
            "How Dumbo Octopuses Move Three Miles Below the Surface",
            "Life Beside a 700-Degree Hydrothermal Vent",
            "Why Glass Sponges Live for Thousands of Years",
            "What Actually Happens to Light Below 1,000 Meters",
            "The Deep-Sea Anglerfish and Its Bacterial Lantern",
            "How Giant Isopods Survive Years Between Meals",
            "Underwater Lakes of Brine on the Ocean Floor",
            "How ROV Deep Discoverer Explores the Abyss",
            "The Bioluminescent Alarm Systems of Deep-Sea Jellyfish",
        'How Vampire Squids Drift Through Oxygen-Poor Water',
        'The Snailfish That Lives in the Deepest Trench',
        'What Falls to the Seafloor After a Surface Bloom',
        'The Grenadier Fish Waiting Beside a Whale Fall',
        'How Cold-Water Corals Build Deep Reefs',
        ),
    },
}

# Fresh queues for the next distribution round; kept separate so the curated
# originals above stay readable.
QUEUE_EXTENSION = {
    "reflection": (
        "Mary at the Tomb: When Grief Looks for Jesus",
        "The Persistent Widow: When Prayer Feels Unanswered",
        "Bartimaeus by the Road: When You Cry Out Anyway",
        "The Servant Girl's Courage: When Small Faith Speaks",
        "Jonah Under the Plant: When Mercy Offends",
        "The Road to Emmaus: When Scripture Walks Beside You",
    ),
    "zaflas": (
        "Por que a rotação de pastagem evita verminose?",
        "Como a época de semeadura muda o estande?",
        "O que o teor de proteína diz sobre a silagem?",
        "Por que o trator patina na curva de nível?",
        "Quando o fósforo fica indisponível no solo?",
        "Como o clima afeta a qualidade do algodão?",
    ),
    "zanata": (
        "The Prince by Machiavelli: How Power Keeps Itself",
        "Leviathan by Hobbes: Why People Trade Freedom for Order",
        "Silent Spring by Rachel Carson: The Cost of a Quiet Morning",
        "The Selfish Gene by Dawkins: Why Cooperation Can Be Selfish",
        "The Human Condition by Arendt: What Work and Action Mean",
        "Nickel and Dimed by Ehrenreich: When Work Does Not Pay",
    ),
    "fallem-prince": (
        "The Lamplighter Who Never Reached the Last Street",
        "The Cartographer of a Country That Forgot Its Name",
        "The Bell That Rang Only for the Drowned",
        "The Widow Who Sold the Sea",
        "The Clockmaker's Unfinished Confession",
        "The Orchard Where No Bird Sang",
    ),
    "infinite-random-worlds": (
        "On a world where shadows arrive before their owners, a boy must hide his own.",
        "In a city built inside a sleeping whale, a mechanic hears the heart slow down.",
        "On a moon where every lie becomes visible, a diplomat must tell the truth.",
        "In a country where roads remember everyone who walks them, a courier is followed.",
        "On a planet where winter is a living creature, a farmer must negotiate with it.",
        "In a village where the sea visits once a year, a girl waits for the tide to speak.",
    ),
    "vocal-pages": (
        "The Unsent Birthday Message",
        "The Coffee Cup on the Windowsill",
        "The Friend You Outgrew",
        "The Job You Left at the Right Time",
        "The Apology You Never Got",
        "The Sunday Evening Feeling",
    ),
    "midnight-tales": (
        "The Lighthouse That Kept a Winter Diary",
        "The Gardener of the Moonlit Greenhouse",
        "The Library Beneath the Lake",
        "The Inn Where the Road Ends",
        "The Shepherd of the Sleeping Hills",
        "The House That Learned to Breathe",
    ),
    "sepia-atlas": (
        "The Last Streetcar of 1910",
        "A Summer on the Farm in 1905",
        "The Photographer of Ellis Island",
        "The Factory Bell at Dawn",
        "The Flood That Changed a Town",
        "The Plain of the 1904 Fair",
    ),
    "bathylora": (
        "The Fish That Waits in the Dark",
        "A Brine Pool on the Seafloor",
        "The Octopus of the Abyssal Plain",
        "What a Whale Fall Feeds",
        "The Glow of a Comb Jelly",
        "The Sound of a Deep-Sea Volcano",
    ),
}
for _slug, _topics in QUEUE_EXTENSION.items():
    CHANNELS[_slug]["topics"] = CHANNELS[_slug]["topics"] + _topics

QUEUE_EXTENSION_2 = {
    "sepia-atlas": (
        "A Boarding House Breakfast in 1905",
        "The Letter That Took Six Weeks to Arrive",
        "When the Circus Came to Town in 1902",
        "The Icebox Before the Refrigerator",
        "A Sunday Drive in 1908",
        "The Corner Drugstore in 1910",
        "The Schoolteacher's One-Room Year",
        "The Flood That Took the Bridge",
        "A Photograph of Main Street, 1904",
        "The Night the Lights Went Out",
    ),
    "bathylora": (
        "The Octopus That Broods for Four Years",
        "A Whale Skeleton Full of Life",
        "The Fish with a Lantern on Its Head",
        "What Lives at Four Thousand Meters?",
        "The Glass Sponge That Filters the Dark",
        "A Brine Pool at the Bottom of the Sea",
        "The Jellyfish That Glows When Touched",
        "The Squid That Lives Without Sunlight",
        "How a Vent Chimney Grows",
        "The Sound of a Deep-Sea Volcano",
    ),
}
for _slug, _topics in QUEUE_EXTENSION_2.items():
    CHANNELS[_slug]["topics"] = CHANNELS[_slug]["topics"] + _topics


QUEUE_EXTENSION_3 = {
    "whispers-from-heaven": (
        "The Widow Who Fed the Prophet First",
        "The Servant Girl Who Spoke the Name",
        "The Well Where Three Generations Waited",
        "The Prison That Could Not Hold the Song",
        "The Table Set for the One Who Left",
    ),
    "midnight-tales": (
        "The Lighthouse Keeper Who Painted the Fog",
        "The Apothecary's Garden of Sleeping Flowers",
        "The Last Tram Through the Snow",
        "The Bookbinder Who Repaired Dreams",
        "The Teahouse at the Edge of the Rain",
    ),
    "zanata": (
        "The Art of War by Sun Tzu: Winning Before the First Battle",
        "Meditations by Marcus Aurelius: The Discipline of the Present",
        "The Republic by Plato: The Price of Justice",
    ),
}
for _slug, _topics in QUEUE_EXTENSION_3.items():
    CHANNELS[_slug]["topics"] = CHANNELS[_slug]["topics"] + _topics


QUEUE_EXTENSION_4 = {
    "zaflas": (
        "Como o pastejo rotacionado recupera pastagens degradadas",
        "Pulverização noturna: o que muda com a inversão térmica",
        "Manejo de bezerros na desmama: menos estresse, mais peso",
        "Sombreamento no confinamento: o efeito no consumo e no ganho",
    ),
    "fallem-prince": (
        "Why We Mistake Intensity for Meaning",
        "The Quiet Violence of Always Being Busy",
        "What We Owe to the Person We Used to Be",
        "The Fear of Being Ordinary",
    ),
    "infinite-random-worlds": (
        "A City Where Every Door Opens to the Same Room",
        "The Ocean That Remembers Every Ship",
        "A World Where Sleep Is a Place You Can Visit",
        "The Library That Only Lends Forgotten Memories",
    ),
    "vocal-pages": (
        "The Friend You Outgrew Without Noticing",
        "The Version of You That Only Exists in Old Photos",
        "The Silence After a Difficult Conversation",
        "The Habit of Apologizing Before You Speak",
    ),
}
for _slug, _topics in QUEUE_EXTENSION_4.items():
    CHANNELS[_slug]["topics"] = CHANNELS[_slug]["topics"] + _topics


# Owner request 2026-12-10: 60 Shorts across the channels. The water-fill by queue end needs these fresh topics
# (Reflection 21, Infinite 10, Zaflas 8, Sepia Atlas 5, Zanata 3, Vocal Pages 2, Story & Prayer 1). Zaflas stays
# Brazilian Portuguese; every other channel is English. Scripture is never invented: the biblical topics name a
# story and the Short is written from it.
QUEUE_EXTENSION_5 = {
    "reflection": (
        "Naomi: When Grief Rewrites Your Name",
        "Ruth in the Field: When Loyalty Finds a Harvest",
        "Joseph in the Pit: When Family Becomes the Wound",
        "Hagar in the Desert: When You Feel Unseen",
        "Jacob at the Ford: When You Wrestle Until Dawn",
        "Moses at the Bush: When You Say Send Someone Else",
        "Rahab at the Window: When Faith Hangs by a Scarlet Cord",
        "Gideon in the Winepress: When You Hide From Your Calling",
        "Samuel in the Night: When You Hear Your Name Called",
        "David in the Cave: When You Choose Mercy Over Revenge",
        "Abigail on the Road: When Wisdom Steps Between Two Fires",
        "Elisha's Servant: When Your Eyes Are Opened to Help",
        "The Widow's Oil: When You Have Only a Little Left",
        "Daniel in the Lions' Den: When Prayer Is a Habit, Not a Crisis",
        "Esther at the Gate: When Courage Costs Everything",
        "Nehemiah on the Wall: When Rebuilding Starts With a Prayer",
        "Martha at the Table: When Busyness Crowds Out Presence",
        "Zacchaeus in the Tree: When Curiosity Becomes Repentance",
        "Bartimaeus by the Road: When You Refuse to Stay Quiet",
        "Thomas in the Room: When Doubt Asks for Proof",
        "Paul in the Prison: When Chains Cannot Silence Praise",
    ),
    "infinite-random-worlds": (
        "A City Built Inside a Sleeping Giant's Dream",
        "The Moon That Lends Its Gravity",
        "A Desert Where Every Footstep Plants a Star",
        "The Train That Visits Only Forgotten Stations",
        "A World Where Shadows Keep the Memories",
        "The Island That Drifts Toward Lonely Sailors",
        "A Forest Where the Seasons Argue",
        "The Clockmaker of the Last Tomorrow",
        "A Planet Where Rain Falls as Music",
        "The Bridge Between Two Different Skies",
    ),
    "zaflas": (
        "Por que a regulagem do bico muda o tamanho da gota?",
        "Como a compactação do solo reduz a produtividade da soja?",
        "O que o pH da água faz na calda de pulverização?",
        "Rotação de pastagem: como evitar o sobrepastejo?",
        "Silagem de milho: qual é o ponto certo de colheita?",
        "Como o sal mineral muda o ganho do gado a pasto?",
        "Terraceamento: como segurar a enxurrada na lavoura?",
        "Por que a análise de solo vem antes da adubação?",
    ),
    "sepia-atlas": (
        "The Milkman's Morning Route in 1907",
        "A Parlor Piano and the Evening Sing-Along",
        "The Day the Telephone Came to Town",
        "A Country Fair Quilt Competition, 1903",
        "The Ferry Crossing Before the Bridge",
    ),
    "zanata": (
        "The Prince by Machiavelli: Power and the Price of Being Feared",
        "Man's Search for Meaning by Viktor Frankl: Finding Purpose in Suffering",
        "Thinking, Fast and Slow by Daniel Kahneman: The Two Systems of the Mind",
    ),
    "vocal-pages": (
        "The Message You Typed and Never Sent",
        "The Comfort of a Familiar Footstep",
    ),
    "story-and-prayer": (
        "The Widow's Two Coins: A Prayer for Small Offerings",
    ),
}
for _slug, _topics in QUEUE_EXTENSION_5.items():
    CHANNELS[_slug]["topics"] = CHANNELS[_slug]["topics"] + _topics


# 2026-12-10 night: two Zaflas topics failed to get their own image three times in a row, so the shortfall needs
# fresh Brazilian Portuguese topics to draw from.
QUEUE_EXTENSION_6 = {
    "zaflas": (
        "Como a densidade de plantio muda a produtividade do milho?",
        "Por que o manejo de plantas daninhas começa antes do plantio?",
        "Ureia ou nitrato: qual perde menos nitrogênio no campo?",
        "O que o escore corporal diz sobre a vaca em lactação?",
        "Quando vale a pena fazer calagem em plantio direto?",
        "Por que a tríplice lavagem das embalagens de defensivos importa?",
    ),
}
for _slug, _topics in QUEUE_EXTENSION_6.items():
    CHANNELS[_slug]["topics"] = CHANNELS[_slug]["topics"] + _topics


# 2026-12-11: another 60-Short distribution. Reflection runs four a day, so its queue ends first and takes most of
# the plan; the other channels get a few fresh topics each, with margin for the attempts that fail once.
QUEUE_EXTENSION_7 = {
    "reflection": (
        "Abraham on the Mountain: When Faith Climbs in Silence",
        "Sarah in the Tent: When Laughter Follows a Long Wait",
        "Isaac at the Well: When You Dig Again After Loss",
        "Rebekah at the Spring: When a Simple Kindness Opens a Future",
        "Jacob's Dream at Bethel: When a Stone Becomes an Altar",
        "Joseph and His Brothers: When Forgiveness Closes the Door on Revenge",
        "Miriam by the River: When a Sister Watches and Waits",
        "Aaron and Hur: When Friends Hold Up Your Arms",
        "Joshua at Jericho: When the Wall Falls Without a Fight",
        "Caleb at Eighty-Five: When You Still Ask for the Mountain",
        "Samson in the Mill: When Strength Returns Through Surrender",
        "Jonathan's Covenant: When Friendship Costs a Crown",
        "David and Mephibosheth: When Kindness Sets a Place at the Table",
        "Solomon's Prayer: When You Ask for Wisdom Instead of Wealth",
        "Elijah at the Brook: When Provision Comes by Ravens",
        "Naaman at the Jordan: When the Cure Looks Too Simple",
        "The Shunammite Woman: When Hospitality Opens a Door",
        "Hezekiah's Prayer: When You Spread the Letter Before God",
        "Ezra Reading the Law: When a People Weep and Then Rejoice",
        "Job's Friends: When Silence Comforts Better Than Answers",
        "Isaiah's Coal: When a Calling Begins With Cleansing",
        "Jeremiah at the Potter's House: When You Are Reshaped",
        "Ezekiel and the Dry Bones: When Hope Breathes Again",
        "Jonah in the Fish: When a Prayer Rises From the Depths",
        "Habakkuk on the Watchtower: When You Wait for an Answer",
        "Zechariah and Elizabeth: When an Old Prayer Is Answered Late",
        "Mary's Yes: When You Say Let It Be",
        "Joseph's Dream: When Obedience Is Quiet",
        "The Shepherds at Night: When Good News Finds the Ordinary",
        "Simeon in the Temple: When a Long Wait Ends in Peace",
        "Jesus Calms the Storm: When the Boat Is Filling With Water",
        "Peter Walks on the Water: When Fear Looks Down",
        "The Widow of Nain: When Compassion Stops the Funeral",
        "Jairus and His Daughter: When Hope Arrives Late",
        "The Lost Sheep: When One Is Worth the Search",
        "The Mustard Seed: When Small Faith Grows",
        "The Man at the Pool: When Someone Asks If You Want to Be Well",
        "Lazarus: When Jesus Weeps at the Tomb",
        "Peter Restored by the Fire: When Failure Is Not the Last Word",
        "The Thief on the Cross: When Mercy Comes at the Last Hour",
        "Lydia by the River: When a Heart Is Opened",
        "Ananias and Saul: When You Obey Toward Your Enemy",
        "Dorcas: When Quiet Service Is Remembered",
        "Barnabas: When Encouragement Opens a Door",
        "Onesimus and Philemon: When a Runaway Becomes a Brother",
    ),
    "zaflas": (
        "Por que a ferrugem asiática exige monitoramento antes do sintoma?",
        "Como o ponto de colheita muda a qualidade do café?",
        "O que a ordenha bem feita muda na contagem de células somáticas?",
        "Quando a irrigação por pivô desperdiça água na lavoura?",
        "Como o consórcio de milho com braquiária forma palhada?",
        "O que a lotação animal diz sobre a saúde da pastagem?",
        "Por que o armazenamento do grão depende da aeração?",
    ),
    "zanata": (
        "Civilization and Its Discontents by Freud: The Price of Living Together",
        "The Protestant Ethic by Max Weber: Work as a Calling",
        "The Theory of the Leisure Class by Veblen: Why We Display What We Own",
        "Discipline and Punish by Foucault: How Being Watched Shapes Us",
        "Fear and Trembling by Kierkegaard: The Leap of Faith",
        "On Liberty by John Stuart Mill: The Limits of Authority",
    ),
    "fallem-prince": (
        "The Courage to Stay in an Unfinished Life",
        "Why We Rehearse Conversations That Never Happen",
        "The Grief We Call Nostalgia",
    ),
    "infinite-random-worlds": (
        "The Lighthouse That Guides Ships Across the Stars",
        "A City Where Every Clock Tells a Different Hour",
        "The Mountain That Walks One Step Each Year",
        "A World Where Colors Are Traded Like Coins",
        "The Orchard of Falling Stars",
    ),
    "vocal-pages": (
        "The Voicemail You Never Deleted",
        "The Friend Who Stopped Calling and Why You Never Did",
        "The Song That Takes You Back Without Asking",
        "The Kindness of a Neighbor You Never Thanked",
        "The Day You Stopped Waiting for an Apology",
        "The Handwriting You Would Know Anywhere",
    ),
    "story-and-prayer": (
        "A Prayer for the Week You Cannot Face",
        "When You Cannot Forgive Yet: A Quiet Prayer",
        "The Psalm for a Restless Night",
        "A Prayer for Someone Who Is Sick",
        "When Gratitude Feels Hard, Begin Here",
        "The Shepherd Who Walks Beside You: A Prayer From Psalm 23",
    ),
    "midnight-tales": (
        "The Night Watchman of the Sleeping Library",
        "The Windmill That Ground Dreams to Flour",
        "The Ferryman of the Misty Lake",
        "The Candle Maker of the Quiet Hills",
        "The Observatory on the Snowy Summit",
        "The Cartographer Who Mapped Only Dreams",
    ),
    "sepia-atlas": (
        "A Lamplighter's Evening Round in 1906",
        "The Blacksmith's Shop at Dawn, 1900",
        "A Washday Behind the Tenement, 1908",
        "The Cracker Barrel Talk at the General Store",
        "A Rural Mail Carrier's Winter Route, 1909",
        "The Newsboys of 1910",
    ),
    "bathylora": (
        "How Deep-Sea Tube Worms Live Without a Mouth",
        "What a Seafloor Methane Seep Feeds",
        "How Marine Snow Feeds the Deep",
        "The Colossal Squid and Its Rotating Hooks",
        "The Barreleye Fish and Its Transparent Head",
    ),
}
for _slug, _topics in QUEUE_EXTENSION_7.items():
    CHANNELS[_slug]["topics"] = CHANNELS[_slug]["topics"] + _topics


# 2026-12-13: a fourth 60-Short distribution. Only 49 fresh topics were left; Reflection (four a day) needs about 24
# of the 60, so it gets the most new topics. Every channel gets its share plus margin for the attempts that fail
# once. Zaflas topics are Brazilian Portuguese; Sepia Atlas and Bathylora stay factual (no invented discoveries).
QUEUE_EXTENSION_8 = {
    "reflection": (
        "Enoch Walked With God: When Daily Steps Become a Life",
        "Noah and the Rainbow: When a Promise Is Painted in the Sky",
        "Abraham and the Three Visitors: When Hospitality Hosts Heaven",
        "Rachel and Leah: When You Are Seen Beyond Comparison",
        "The Bronze Serpent: When You Look Up and Live",
        "Balaam's Donkey: When the Unlikely Voice Speaks Truth",
        "Samuel Anoints David: When God Looks at the Heart",
        "David's Psalm of Repentance: When You Finally Say I Have Sinned",
        "Elijah on Mount Carmel: When Fire Answers a Quiet Prayer",
        "Elisha and the Floating Axe Head: When Small Losses Matter to God",
        "The Four Lepers at the Gate: When Nothing to Lose Becomes Good News",
        "Josiah Finds the Book: When a Forgotten Word Changes a Nation",
        "Job on the Ash Heap: When You Praise Without Answers",
        "Hosea and Gomer: When Love Keeps Calling You Back",
        "John the Baptist in the Wilderness: When You Prepare the Way",
        "The Wise Men's Journey: When You Follow a Star Into the Unknown",
        "Jesus at Twelve in the Temple: When Questions Find a Home",
        "Nathanael Under the Fig Tree: When You Are Known Before You Speak",
        "The Wedding at Cana: When the Wine Runs Out",
        "Nicodemus by Night: When Questions Come in the Dark",
        "The Boy's Lunch: When a Little Is Enough for Five Thousand",
        "The Sower: When the Seed Finds Good Soil",
        "The Pearl of Great Price: When You Hold Nothing Back for One Thing",
        "The Widow's Offering: When the Smallest Gift Is the Greatest",
        "Gethsemane: When Prayer Sounds Like Not My Will",
        "Paul on the Damascus Road: When Light Interrupts a Plan",
        "Cornelius in Caesarea: When a Prayer Is Heard Across Borders",
        "Priscilla and Aquila: When a Couple Opens Their Home",
    ),
    "zaflas": (
        "Como a época da poda muda a produção do cafezal?",
        "O que a análise foliar mostra que a análise de solo não mostra?",
        "Como o vazio sanitário reduz a ferrugem da soja?",
        "Por que o plantio direto exige rotação de culturas?",
        "Quando o creep feeding compensa na cria do bezerro?",
    ),
    "infinite-random-worlds": (
        "The Harbor Where Ships Arrive From Yesterday",
        "A Village That Sleeps Through Every Third Day",
        "The Bell Tower That Rings for Distant Stars",
        "A Planet Where Every Door Leads to a Different Season",
    ),
    "bathylora": (
        "How Hadal Amphipods Thrive Under Crushing Pressure",
        "The Lanternfish Migration: The Largest Daily Movement of Life on Earth",
        "How Deep-Sea Corals Record the History of the Ocean",
        "What the Floor of the Mariana Trench Looks Like",
    ),
    "sepia-atlas": (
        "A Cobbler's Window on a Crowded Street, 1905",
        "Coal Delivery Day on a City Street, 1907",
        "The Ice Harvest on a Frozen Pond, 1904",
        "A Cable Car Climbing a City Hill in 1900",
        "The Penny Postcard and the Rise of Letters Home",
    ),
    "story-and-prayer": (
        "A Prayer for When You Are Too Tired to Pray",
        "When You Are Afraid for Someone You Love: A Quiet Prayer",
        "The Verse for When You Feel Forgotten",
        "A Prayer for the New Year Ahead",
    ),
    "zanata": (
        "The Myth of Sisyphus by Camus: Finding Joy in the Climb",
        "The Metamorphosis by Kafka: When You Become a Burden to Your Own Family",
        "Letters From a Stoic by Seneca: The Shortness of Time",
        "The Social Contract by Rousseau: Freedom Under Shared Rules",
    ),
    "vocal-pages": (
        "The Jacket That Still Smells Like Them",
        "The Last Time You Walked Down the Old Street",
        "The Compliment You Never Forgot",
    ),
    "midnight-tales": (
        "The Beekeeper of the Silent Orchard",
        "The Lantern Seller of the Quiet Harbor",
    ),
}
for _slug, _topics in QUEUE_EXTENSION_8.items():
    CHANNELS[_slug]["topics"] = CHANNELS[_slug]["topics"] + _topics



def log(message: str) -> None:
    print(f"[faith-shorts] {message}", flush=True)


def occupied_slots(root: Path) -> set[tuple[int, int, int, int]]:
    slots = set()
    for upload in root.glob("*/upload.json"):
        try:
            data = json.loads(upload.read_text(encoding="utf-8"))
            slot = datetime.strptime(data.get("slot", ""), "%Y-%m-%d %H:%M")
        except (OSError, ValueError):
            continue
        if data.get("scheduled"):
            slots.add((slot.year, slot.month, slot.day, slot.hour))
    return slots


def short_slots(count: int, hours: tuple[int, ...], start: date,
                skip: int = 0,
                occupied: set[tuple[int, int, int, int]] | None = None,
                interval_days: int = 1, *, now: datetime | None = None) -> list[datetime]:
    slots = []
    day = start
    earliest = (now or datetime.now()) + timedelta(minutes=config.MIN_LEAD_MINUTES)
    while len(slots) < count + skip:
        for hour in hours:
            slot = datetime.combine(day, dtime(hour=hour))
            if slot > earliest and not (
                    occupied and (slot.year, slot.month, slot.day, slot.hour) in occupied):
                slots.append(slot)
                if len(slots) == count + skip:
                    return slots[skip:]
        day += timedelta(days=interval_days)
    return slots


def background_signature(path: Path) -> int:
    from PIL import Image

    with Image.open(path) as image:
        small = image.convert("L").resize((16, 16), Image.Resampling.LANCZOS)
        pixels = list(small.getdata())
    mean = sum(pixels) / len(pixels)
    return sum(1 << index for index, value in enumerate(pixels) if value > mean)


def _background_edge_signature(path: Path) -> int:
    from PIL import Image

    with Image.open(path) as image:
        pixels = image.convert("L").resize((17, 16), Image.Resampling.LANCZOS).tobytes()
    signature = 0
    for row in range(16):
        for column in range(16):
            offset = row * 17 + column
            if pixels[offset] > pixels[offset + 1]:
                signature |= 1 << (row * 16 + column)
    return signature


def similar_background(root: Path, run_dir: Path, limit: int = 24) -> Path | None:
    current = run_dir / "thumbnail.png"
    if not current.is_file():
        return None
    signature = background_signature(current)
    edges = None
    for other in root.glob("*/thumbnail.png"):
        if other.parent == run_dir or not other.is_file():
            continue
        try:
            if (signature ^ background_signature(other)).bit_count() >= limit:
                continue
            if edges is None:
                edges = _background_edge_signature(current)
            edge_distance = (edges ^ _background_edge_signature(other)).bit_count()
        except OSError:
            continue
        if edge_distance < 96:
            return other
    return None


def ensure_unique_background(gen, run_dir: Path, root: Path, *, regenerate=None) -> None:
    """Keep a near-duplicate attempt and generate one different scene."""
    duplicate = similar_background(root, run_dir)
    if duplicate is None:
        return
    log(f"background too similar to {duplicate.parent.name}; generating a new scene")
    stamp = time.time_ns()
    (run_dir / "thumbnail.png").rename(run_dir / f"thumbnail-similar-{stamp}.png")
    state = run_dir / ".codex-media" / "thumbnail"
    if state.is_dir():
        state.rename(state.with_name(f"thumbnail-attempt-{stamp}"))
    variation = ("Create a clearly different scene from the previous attempt: change the "
                 "place, the objects, the light and the composition.")
    if regenerate is None:
        assets.generate_thumbnail(gen, run_dir, "short-background", variation=variation)
    else:
        regenerate(variation)
    if similar_background(root, run_dir) is not None:
        raise RuntimeError("the replacement background is also too similar to another Short")


def _validate_script(text: str, language: str) -> str:
    words = len(text.split())
    if not 60 <= words <= 180:
        raise RuntimeError(f"short narration has an unexpected length ({words} words)")
    if language == "pt-BR":
        if not chat.is_brazilian_portuguese(text):
            raise RuntimeError("short narration is not in Brazilian Portuguese")
    else:
        english = {"the", "and", "you", "your", "was", "were", "with", "this", "from", "of", "in"}
        words_in_text = set(re.findall(r"[a-z]+", text.lower()))
        if len(english & words_in_text) < 3 or chat.is_brazilian_portuguese(text):
            raise RuntimeError("short narration is not in English")
    return text


def generate_script(page, topic: str, run_dir: Path) -> str:
    if config.CHANNEL and config.CHANNEL.language == "pt-BR":
        return chat.generate_short(page, topic, run_dir)
    chat.open_gpt(page)
    chat.ensure_logged_in(page)
    header = config.prompt("shorts.txt")
    header += ("\n\nMANDATORY NARRATION LANGUAGE: English. Write the entire spoken short in "
               "English, regardless of the operator message or the browser language. Return "
               "only the narration text.")
    chat.send_text(page, header + "\n\nTheme: " + topic)
    log(f"script prompt sent: {topic}")
    chat.wait_for_assistant(page)
    text = _validate_script(chat.clean_article(chat.copy_last(page)), "en")
    (run_dir / "short.txt").write_text(text, encoding="utf-8")
    log(f"short saved: {len(text)} chars, {len(text.split())} words")
    return text


def _gemini_fallback(stages: set[str], stage: str, error: Exception) -> None:
    if isinstance(error, gemini.GeminiProfileUnavailableError):
        stages.clear()
        log("Gemini profile unavailable; using ChatGPT web for the rest of this channel batch")
    elif isinstance(error, gemini.GeminiCaptureUnavailableError):
        stages.discard("narration")
        log("Gemini audio capture unavailable; using ChatGPT web narration for this channel batch")
    if engine_fallback.failed(f"{stage}: {str(error)[:120]}"):
        log(f"Gemini failed repeatedly; {engine_fallback.describe()}")
    log(f"Gemini {stage} failed ({error}); using ChatGPT web")


def _generate_narration(gen, playwright, topic: str, run_dir: Path, stages: set[str],
                        *, saved_text: str = "") -> str:
    if "narration" in stages and not engine_fallback.usable():
        log(f"{engine_fallback.describe()}; using ChatGPT web for the narration")
    elif "narration" in stages:
        language = config.CHANNEL.language if config.CHANNEL else "en"
        started = time.time()
        try:
            text = saved_text or _validate_script(chat.clean_article(
                gemini.generate_script(topic, language, playwright=playwright)), language)
            (run_dir / "short.txt").write_text(text, encoding="utf-8")
            # Gemini writes the script (and images elsewhere); narration is local ZONOS3.
            from . import zonos
            slug = config.CHANNEL.slug if config.CHANNEL else None
            zonos.narrate(text, run_dir / "narration.aac", channel_slug=slug, kind="short")
            log(f"Gemini short saved: {len(text.split())} words")
            if engine_fallback.succeeded(time.time() - started):
                log(f"Gemini was too slow for this Short; {engine_fallback.describe()}")
            return text
        except Exception as error:
            from . import zonos as _zonos
            if isinstance(error, _zonos.ZonosUnavailable):
                raise
            _gemini_fallback(stages, "narration", error)
    page = gen.new_page()
    try:
        text = saved_text or generate_script(page, topic, run_dir)
    finally:
        page.close()
    from . import zonos
    slug = config.CHANNEL.slug if config.CHANNEL else None
    zonos.narrate(text, run_dir / "narration.aac", channel_slug=slug, kind="short")
    return text


def _gemini_background(playwright, brief: str, variation: str, run_dir: Path) -> None:
    from PIL import Image, ImageOps

    with tempfile.TemporaryDirectory(dir=run_dir) as temporary:
        raw = Path(temporary) / "generated.png"
        gemini.generate_image(f"{brief}\n\n{variation}", raw, playwright=playwright)
        with Image.open(raw) as master:
            if master.width >= master.height:
                raise gemini.GeminiUnavailableError("Gemini image is not portrait")
            final = ImageOps.fit(master.convert("RGB"), (1080, 1920),
                                 Image.Resampling.LANCZOS)
            final.save(raw, format="PNG", optimize=True)
        raw.replace(run_dir / "thumbnail.png")


def _generate_background(gen, playwright, topic: str, text: str, run_dir: Path,
                         root: Path, stages: set[str], *, browser_only: bool) -> None:
    use_gemini = "background" in stages

    def generate(variation=""):
        nonlocal use_gemini
        if use_gemini and engine_fallback.usable():
            started = time.time()
            brief = (f"{topic}\n\n{config.prompt('shorts_background.txt')}\n\n"
                     f"Story context: {text[:400]}\n\nGenerate the final image now.")
            try:
                _gemini_background(playwright, brief, variation, run_dir)
                if engine_fallback.succeeded(time.time() - started):
                    log(f"Gemini was too slow for this image; {engine_fallback.describe()}")
                return
            except Exception as error:
                _gemini_fallback(stages, "background", error)
                use_gemini = False
        assets.generate_thumbnail(gen, run_dir, "short-background", variation=variation,
                                  browser_only=browser_only)

    generate()
    ensure_unique_background(gen, run_dir, root, regenerate=generate)


def metadata(topic: str, text: str, spec: dict | None = None) -> dict:
    spec = spec or {}
    hashtags = spec.get("hashtags", "#shorts #faith #bible #prayer #hope #god")
    tags = spec.get("tags", "faith, bible, prayer, hope, god, short, devotional, scripture")
    description = text.strip() + "\n\n" + hashtags + "\n\nTAGS: " + tags
    return {"title": topic + " #Shorts", "description": description, "tags": tags}


def render_short(run_dir: Path) -> Path:
    from src.engine.audio_mixer import get_audio_duration
    from src.engine.subtitle_generator import save_ass_subtitles
    from src.engine.video_composer import render_single_pass_video

    narration = run_dir / "narration.aac"
    duration = get_audio_duration(narration)
    if duration <= 0:
        raise RuntimeError("short narration duration is unknown")
    segments = render.transcribe_narration(narration)
    if not segments:
        raise RuntimeError("short transcription produced no text")
    subtitle = save_ass_subtitles(
        segments, run_dir / "narration.ass", font_size=72, width=1080, height=1920,
        alignment=5, outline_width=5, margin_horizontal=72)
    output = run_dir / "video.mp4"
    ok = render_single_pass_video(
        image_path=run_dir / "thumbnail.png", narr_path=narration, bgm_path=None,
        subtitle_path=subtitle, output_path=output, narr_vol=config.NARRATION_VOLUME,
        bgm_vol=0.0, width=1080, height=1920, fps=30, total_duration=duration,
        background_is_video=False)
    if not ok:
        raise RuntimeError("short render failed")
    log(f"video saved: {output} ({output.stat().st_size} bytes)")
    return output


def published_longs(context) -> list[dict]:
    """Public, processed long videos of the channel, used as Short related links."""
    payload = catalog.fetch_creator_videos(context)
    found: list[dict] = []

    def walk(node):
        if isinstance(node, dict):
            try:
                length = int(node.get("lengthSeconds") or 0)
            except (TypeError, ValueError):
                length = 0
            if (node.get("videoId") and length >= 120
                    and node.get("privacy") == "VIDEO_PRIVACY_PUBLIC"
                    and node.get("status") == "VIDEO_STATUS_PROCESSED"):
                found.append({"videoId": node["videoId"], "title": node.get("title", "")})
            for value in node.values():
                walk(value)
        elif isinstance(node, list):
            for value in node:
                walk(value)

    walk(payload)
    seen = set()
    unique = []
    for row in found:
        if row["videoId"] not in seen:
            seen.add(row["videoId"])
            unique.append(row)
    return unique


def link_related_video(context, video_id: str, title: str) -> bool:
    """Attach an already-published long video to a Short in the Studio editor."""
    page = youtube.open_edit(context, video_id)
    try:
        expected = " ".join(title.split())

        def selected_title() -> bool:
            lines = page.locator("body").inner_text().splitlines()
            return (page.get_by_text(title, exact=True).count() == 1
                    and any(" ".join(line.split()) == expected for line in lines))

        if selected_title():
            return True
        opened = False
        for label in ("Related video", "Vídeo relacionado"):
            button = page.get_by_text(label, exact=False)
            if button.count():
                button.first.click()
                page.wait_for_timeout(3500)
                opened = True
                break
        if not opened:
            return False
        search = page.locator("#search-yours")
        if search.count():
            search.first.fill(title[:70])
            page.wait_for_timeout(2500)
        match = page.get_by_text(title, exact=True)
        if match.count() != 1:
            return False
        card = page.locator("ytcp-entity-card").filter(has=match).first
        if not card.count():
            return False
        card.click()
        page.wait_for_timeout(2000)
        for name in ("Select", "Selecionar"):
            confirm = page.get_by_role("button", name=name, exact=True)
            if confirm.count() and confirm.last.is_visible():
                confirm.last.click()
                page.wait_for_timeout(1500)
                break
        page.evaluate("()=>document.querySelector('#save')?.click()")
        page.wait_for_timeout(4000)
        page.reload(wait_until="domcontentloaded")
        page.wait_for_timeout(7000)
        return selected_title()
    finally:
        page.close()


def queued_topics(channel_slug: str, root: Path, start_index: int = 0) -> list[str]:
    """Return distinct topics with no existing production attempt."""
    topics = {}
    for topic in CHANNELS[channel_slug]["topics"][start_index:]:
        key = logic.slug(topic)
        run_dir = root / key
        if not any((run_dir / name).exists()
                   for name in ("topic.txt", "record.json", "upload.json")):
            topics.setdefault(key, topic)
    return list(topics.values())


def _open_studio(cdp_port):
    playwright = sync_playwright().start()
    try:
        browser = runtime.connect_cdp(playwright, f"http://127.0.0.1:{cdp_port}")
        context = browser.contexts[0]
        with runtime.defer_login_requests():
            account.ensure_channel(context)
            try:
                from . import site_cta  # religion channels: pin the landing-page comment on new public videos
                if site_cta.enabled(config.CHANNEL.slug if config.CHANNEL else ""):
                    site_cta.pin_published(context, limit=3)
            except Exception as error:
                log(f"call-to-action pin warning: {error}")
            try:
                from . import details_repair  # Shorts scheduled before Studio kept their title (never a file name)
                details_repair.repair_pending(context, config.DATA_DIR / "shorts")
            except runtime.DeferredLogin:
                raise
            except Exception as error:
                log(f"details repair warning: {error}")
            return playwright, browser, context, published_longs(context)
    except Exception:
        playwright.stop()
        raise


@contextmanager
def _studio_connection(cdp_port):
    with ThreadPoolExecutor(max_workers=1, thread_name_prefix="shorts-studio") as studio:
        playwright, _browser, context, longs = studio.submit(_open_studio, cdp_port).result()
        try:
            yield studio, context, longs
        finally:
            studio.submit(playwright.stop).result()


def _publish_short(context, run_dir, meta, slot, topic, started, longs, used_links):
    with runtime.defer_login_requests():
        result = youtube.upload_and_schedule_with_context(
            context, run_dir, meta, slot, custom_thumbnail=False, end_screen=False)
        video_id = result.get("videoId")
        if not video_id or not result.get("scheduled"):
            raise RuntimeError("Studio did not confirm the scheduled Short")
        log(f"scheduled {topic} at {logic.slot_label(slot)} ({time.time() - started:.0f}s)")
        if result.get("detailsApplied") is False:
            from . import details_repair  # scheduled, but Studio did not keep the title: journal it for the repair
            details_repair.note_pending(run_dir, video_id)
        if longs:
            target = longs[len(used_links) % len(longs)]
            try:
                linked = link_related_video(context, video_id, target["title"])
            except runtime.DeferredLogin:
                raise
            except Exception as error:
                log(f"related video warning for {topic}: {error}")
            else:
                if linked:
                    used_links.append(target["videoId"])
                    log(f"related {video_id} -> {target['videoId']}")
                else:
                    log(f"related video not linked for {video_id}")


def _record_failure(failures, topic, stage, error):
    failures.append((topic, str(error)))
    log(f"{stage} failure for {topic}: {error}")
    detail = " ".join(str(error).split())
    try:
        with (config.DATA / "incidents.log").open("a", encoding="utf-8") as incidents:
            incidents.write(f"{datetime.now().isoformat(timespec='seconds')} "
                            f"faith-shorts {config.CHANNEL.slug} {stage} {topic}: {detail}\n")
    except OSError as journal_error:
        log(f"could not record Short incident: {journal_error}")


def _finish_upload(pending, failures):
    if pending is None:
        return
    topic, future = pending
    try:
        future.result()
    except Exception as error:
        _record_failure(failures, topic, "upload", error)
        if isinstance(error, runtime.DeferredLogin):
            raise


RELIGION_CHANNELS = ("reflection", "whispers-from-heaven", "story-and-prayer")
# Owner rule 2026-12-14 (never to be changed): the word of reflection Shorts use the same library as the Whispers From
# Heaven Shorts, the Paper Diorama library (tools/paper_film). Never the procedural "illuminated glass" mosaic.
PAPER_ONLY_CHANNELS = ("reflection",)


def _topic_mode(channel_slug: str, index: int, visual_mode: str | None) -> str:
    """Per-Short visual mode. Religion channels interleave sacred procedural animation
    (local biblical-assets library) with static image + subtitles by default
    (owner decision 2026-12-09) unless a mode is forced explicitly."""
    if visual_mode in ("static", "ai-video", "procedural"):
        return visual_mode
    if channel_slug in RELIGION_CHANNELS:
        return "procedural" if index % 2 == 0 else "static"
    return "static"


def run(channel_slug: str, count: int = 5, start: date | None = None,
        skip_slots: int = 0, start_index: int = 0, engine: str = "chatgpt",
        *,
        visual_mode: str | None = None, animation_style: str | None = None,
        allow_illustrative: bool = False,
        video_provider: str | None = None,
        video_model: str | None = None,
        max_credits: float | None = None,
        max_scenes: int | None = None,
        fallback_to_static: bool | None = None,
        dry_run: bool = False) -> list:
    if channel_slug in PAPER_ONLY_CHANNELS:
        # Owner rule 2026-12-14, never to be changed: these channels' Shorts are made only with the Paper Diorama
        # library (tools/paper_film), like Whispers From Heaven. No procedural/stained-glass, no still image.
        from . import paper_shorts
        return paper_shorts.run(channel_slug, count, start=start, skip_slots=skip_slots, dry_run=dry_run)
    from .shorts_video import assert_channel_policy, assert_shorts_scope
    from .shorts_video.pipeline import render_ai_short
    from .shorts_video.settings import resolve_runtime_settings

    spec = CHANNELS[channel_slug]
    channels.apply(channel_slug)
    from . import procedural_visual
    if visual_mode == procedural_visual.PROCEDURAL:
        procedural_visual.assert_allowed(channel_slug, allow_illustrative)
    resolved = resolve_runtime_settings(
        visual_mode=visual_mode if visual_mode == "ai-video" else "static",
        provider=video_provider,
        model=video_model,
        max_credits_per_short=max_credits,
        max_scenes_per_short=max_scenes,
        fallback_to_static=fallback_to_static,
    )
    effective_mode = resolved["visual_mode"]
    assert_shorts_scope("shorts", width=1080, height=1920, visual_mode=effective_mode)
    if effective_mode == "ai-video":
        assert_channel_policy(channel_slug, resolved)

    root = config.DATA_DIR / "shorts"
    topics = queued_topics(channel_slug, root, start_index)[:count]
    if len(topics) < count:
        raise RuntimeError(f"only {len(topics)} unused Short topics left for {channel_slug}")
    slots = short_slots(len(topics), spec["hours"],
                        start or (date.today() + timedelta(days=1)), skip_slots,
                        occupied_slots(config.DATA_DIR / "shorts"),
                        spec.get("interval_days", 1))
    if dry_run:
        for index, (topic, slot) in enumerate(zip(topics, slots)):
            run_dir = root / logic.slug(topic)
            run_dir.mkdir(parents=True, exist_ok=True)
            short_path = run_dir / "short.txt"
            script_text = short_path.read_text(encoding="utf-8") if short_path.is_file() else topic
            if effective_mode == "ai-video":
                summary = render_ai_short(
                    run_dir,
                    channel_slug,
                    topic,
                    script_text,
                    visual_mode=effective_mode,
                    video_provider=video_provider,
                    video_model=video_model,
                    max_credits_per_short=max_credits,
                    max_scenes=max_scenes,
                    fallback_to_static=fallback_to_static,
                    dry_run=True,
                )
                log(
                    f"dry-run {topic} ({logic.slot_label(slot)}): provider={summary['provider']} "
                    f"model={summary['model']} scenes={summary['scene_count']} "
                    f"est_credits={summary['estimated_credits']} budget={summary['budget_reason']}"
                )
            elif _topic_mode(channel_slug, index, visual_mode) == "procedural":
                style = animation_style or procedural_visual.default_style(channel_slug)
                log(f"dry-run {topic} ({logic.slot_label(slot)}): mode=procedural style={style}")
            else:
                log(f"dry-run {topic} ({logic.slot_label(slot)}): mode=static")
        return []

    store = AccountStore()
    upload_account = spec["upload"]
    upload_cdp = store.account(upload_account)["cdp_port"]
    failures = []
    with (
        store.generation_slots(),
        store.profile_lock(upload_account),
        channel_lock(channel_slug),
        sync_playwright() as playwright,
    ):
        store.activate(upload_account)
        runtime.start_hidden_chrome()
        store.activate("legacy")
        runtime.start_hidden_chrome()
        gen_browser, gen = runtime.connect_hidden(playwright)
        studio_opened = False
        try:
            with _studio_connection(upload_cdp) as (studio, up, longs):
                studio_opened = True
                used_links: list[str] = []
                runtime.configure_downloads(gen_browser)
                runtime.configure_extension(gen)
                stages = {"narration", "background"} if engine == "gemini" else set()
                pending = None
                for index, (topic, slot) in enumerate(zip(topics, slots)):
                    topic_mode = _topic_mode(channel_slug, index, visual_mode)
                    if pending is not None and pending[1].done():
                        _finish_upload(pending, failures)
                        pending = None
                    run_dir = root / logic.slug(topic)
                    run_dir.mkdir(parents=True, exist_ok=True)
                    run_dir.chmod(0o700)
                    (run_dir / "topic.txt").write_text(topic, encoding="utf-8")
                    logic.set_run_field(run_dir, topic=topic)
                    started = time.time()
                    try:
                        text = _generate_narration(gen, playwright, topic, run_dir, stages)
                    except Exception as error:
                        _record_failure(failures, topic, "asset", error)
                        continue
                    try:
                        if topic_mode != "procedural":
                            _generate_background(gen, playwright, topic, text, run_dir, root, stages,
                                                 browser_only=engine == "gemini")
                        ai_result = None
                        if topic_mode == "procedural":
                            ai_result = procedural_visual.render_procedural_short(
                                run_dir, channel_slug, topic, text,
                                style=animation_style, allow_illustrative=allow_illustrative)
                        elif effective_mode == "ai-video":
                            ai_result = render_ai_short(
                                run_dir,
                                channel_slug,
                                topic,
                                text,
                                visual_mode=effective_mode,
                                video_provider=video_provider,
                                video_model=video_model,
                                max_credits_per_short=max_credits,
                                max_scenes=max_scenes,
                                fallback_to_static=fallback_to_static,
                                static_fallback_fn=render_short,
                            )
                        else:
                            render_short(run_dir)
                        meta = metadata(topic, text, spec)
                        if ai_result and ai_result.get("visual_mode") == "procedural":
                            procedural_visual.apply_metadata(meta, ai_result)
                        elif ai_result and ai_result.get("visual_mode") == "ai-video":
                            meta["visual_mode"] = "ai-video"
                            meta["video_provider"] = ai_result.get("provider", "")
                            meta["video_model"] = ai_result.get("model", "")
                            meta["synthetic_media_disclosure"] = bool(
                                ai_result.get("synthetic_disclosure_required", True)
                            )
                        (run_dir / "metadata.json").write_text(
                            json.dumps(meta, ensure_ascii=False, indent=2), encoding="utf-8")
                    except Exception as error:
                        _record_failure(failures, topic, "render", error)
                        continue
                    log(f"assets ready for {topic} ({time.time() - started:.0f}s)")
                    _finish_upload(pending, failures)
                    pending = (topic, studio.submit(_publish_short, up, run_dir, meta, slot,
                                                    topic, started, longs, used_links))
                _finish_upload(pending, failures)
        except runtime.DeferredLogin as error:
            if not studio_opened:
                _record_failure(failures, channel_slug, "upload-profile", error)
            store.activate(upload_account)
            runtime.request_login(error.url, str(error))
    return failures
