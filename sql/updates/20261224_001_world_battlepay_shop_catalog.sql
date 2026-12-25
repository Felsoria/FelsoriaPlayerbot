START TRANSACTION;

INSERT INTO `battlepay_display_info` (`DisplayInfoId`, `CreatureDisplayInfoID`, `FileDataID`, `Flags`, `Name1`, `Name2`, `Name3`, `Name4`)
SELECT src.`DisplayInfoId`, src.`CreatureDisplayInfoID`, src.`FileDataID`, src.`Flags`, src.`Name1`, src.`Name2`, src.`Name3`, src.`Name4`
FROM (
    SELECT 150 AS `DisplayInfoId`, 901747 AS `CreatureDisplayInfoID`, NULL AS `FileDataID`, 0 AS `Flags`, 'Enduring Elixir of Wisdom' AS `Name1`, ' ' AS `Name2`, 'Experience gained from killing monsters and completing quests increased by 100%. This item can only be used by players of level 99 and below. Lasts 1 hour.' AS `Name3`, ' ' AS `Name4`
    UNION ALL SELECT 151, 236884, NULL, 0, 'Elixir of Ancient Knowledge', ' ', 'Increases experience gain by 300% for 1 hour. Does not work for players above level 84.', ' '
    UNION ALL SELECT 152, 236883, NULL, 0, 'Elixir of the Rapid Mind', ' ', 'Increases experience gain by 300% for 15 min. Does not work for players above level 99.', ' '
    UNION ALL SELECT 1001, 804461, NULL, 0, 'Armored Bloodwing', ' ', 'This monstrous, flesh-eating bat is the undisputed ruler of the night skies.', ' '
    UNION ALL SELECT 1002, 369225, NULL, 0, 'Celestial Steed', ' ', 'A beacon of hope; a guiding light in the darkness.', ' '
    UNION ALL SELECT 1003, 841541, NULL, 0, 'Enchanted Fey Dragon', ' ', 'This majestic creature is Brightwing\'s older brother. He affirms that she was, in fact, adopted.', ' '
    UNION ALL SELECT 1004, 986420, NULL, 0, 'Grinning Reaver', ' ', 'The difference between a smile and a grin is the difference between a kiss and tasting.', ' '
    UNION ALL SELECT 1005, 576138, NULL, 0, 'Heart of the Aspects', ' ', 'You are Azeroth\'s true guardians and the future of this world is in your hands, for the dawning of the age of mortals has begun. - Alexstrasza', ' '
    UNION ALL SELECT 1006, 943739, NULL, 0, 'Iron Skyreaver', ' ', 'Iron Horde beastmasters bred this rylak for war and then girded it for battle in black steel and smoldering flame.', ' '
    UNION ALL SELECT 1007, 1616898, NULL, 0, 'Luminous Starseeker', ' ', 'Energetic apex hunters of Argus, the panthara hunt by sensing the energy within living things. A panthara approaching a powerful energy source will visibly change color and become more excited.', ' '
    UNION ALL SELECT 1008, 1096090, NULL, 0, 'Mystic Runesaber', ' ', 'Infused with arcane power, the Mystic Runesaber has long been hidden by chaotic nether energies. Recently they have emerged from the shadows in search of ley lines to sate their thirst for magic.', ' '
    UNION ALL SELECT 1009, 773250, NULL, 0, 'Swift Windsteed', ' ', 'One of Pandaria\'s most elusive creatures, said to bring good fortune to its rider.', ' '
    UNION ALL SELECT 1011, 986419, NULL, 0, 'Warforged Nightmare', ' ', 'A nightmarish steed of hardened steel and vengeful spirits, this companion will follow you to the depths of the Firelands and back without complaint.', ' '
    UNION ALL SELECT 1012, 526356, NULL, 0, 'Winged Guardian', ' ', 'Unearthed recently in an ancient tomb, this mighty winged lion may have once served one of the ancient Tol\'vir princes.', ' '
    UNION ALL SELECT 1013, 132199, NULL, 0, 'Riding Turtle', ' ', 'Slow and steady might not always win you the race but it\'ll get you there... eventually.', ' '
    UNION ALL SELECT 1014, 454772, NULL, 0, 'White Riding Camel', ' ', 'Fennimore Quigley is credited with milking the first camel and breaking the record for \"longest unintentional flight,\" all in the same afternoon.', ' '
    UNION ALL SELECT 1015, 298586, NULL, 0, 'Big Blizzard Bear', ' ', 'Whenever you ride this mount, you feel the urge to shout, \"Cry havoc and let slip the murlocs of war!\"', ' '
    UNION ALL SELECT 1016, 1085933, NULL, 0, 'Cindermane Charger', ' ', 'Formed by Ragnaros himself as a gift for the daughter he never had.', ' '
    UNION ALL SELECT 1017, 952015, NULL, 0, 'Reins of the Dread Raven', ' ', 'Filled with the hatred of an ancient god, the dread raven are the Arakkoa\'s most trusted guardians.', ' '
    UNION ALL SELECT 1018, 929300, NULL, 0, 'Emerald Hippogryph', ' ', 'These majestic animals come in various colorings, but the emerald variety can only be tamed by the magic of friendship.', ' '
    UNION ALL SELECT 1019, 853211, NULL, 0, 'Hearthsteed', ' ', 'Each step echoes with the rage of your three opponents.', ' '
    UNION ALL SELECT 1020, 1113192, NULL, 0, 'Reins of the Illidari Felstalker', ' ', 'The Illidari have broken some lesser demons for use against their Legion masters.', ' '
    UNION ALL SELECT 1021, 644374, NULL, 0, 'Imperial Quilen', ' ', 'Favorite pets of the ancient Mogu princes, Quilen make loyal and fearless companions and mounts.', ' '
    UNION ALL SELECT 1022, 399041, NULL, 0, 'Heart of the Nightwing', ' ', 'When you can\'t run, you crawl, and when you can\'t crawl you find someone to carry you.', ' '
    UNION ALL SELECT 1023, 1530249, NULL, 0, 'Primal Flamesaber', ' ', 'The primal landscape of Azeroth was once swarming with elemental creatures of all types.', ' '
    UNION ALL SELECT 1024, 617131, NULL, 0, 'Ruby Panther', ' ', 'Legends say that an ancient pandaren emperor crafted the first jeweled panther for his son after the boy\'s twin brother died of an illness.', ' '
    UNION ALL SELECT 1025, 132226, NULL, 0, 'Swift Zhevra', ' ', 'Zhevras are rarely used as mounts in Azeroth due to their stubborn nature and tendency to bite.', ' '
    UNION ALL SELECT 1026, 370664, NULL, 0, 'X-53 Touring Rocket', ' ', 'Riding a giant cylinder filled with highly explosive goblin rocket fuel all by yourself is just crazy...so bring a friend.', ' '
    UNION ALL SELECT 2001, 930453, NULL, 0, 'Alterac Brew-Pup', ' ', 'A mastiff bred for rescue, the Alterac brewhound\'s bloodline is famous for having found and resuscitated many mountain travelers trapped beneath the snow... and then slobbering all over them.', ' '
    UNION ALL SELECT 2002, 1044790, NULL, 0, 'Argi', ' ', 'Often caught chewing on things they shouldn\'t be, goats were initially blamed for the crash of the Exodar.', ' '
    UNION ALL SELECT 2003, 874857, NULL, 0, 'Blossoming Ancient', ' ', 'This budding ancient is a unique variety in Azeroth, created from the ever-living branches of the Great Tree, and can bloom in any season.', ' '
    UNION ALL SELECT 2004, 1116250, NULL, 0, 'Brightpaw', ' ', 'This magical kitty has so much energy that she will sometimes zip around for no reason whatsoever.', ' '
    UNION ALL SELECT 2005, 132833, NULL, 0, 'Cenarion Hatchling', ' ', 'Not yet the fearsome creatures they grow to in adulthood, the Cenarion hatchlings have an almost harmless appearance that has caught novice trainers of the Cenarion Circle off guard.', ' '
    UNION ALL SELECT 2006, 666530, NULL, 0, 'Cinder Kitten', ' ', 'A playful, purring pyromaniac. Don\'t pet these kittens without fireproof mittens!', ' '
    UNION ALL SELECT 2007, 327735, NULL, 0, 'Gryphon Hatchling', ' ', 'A gift from the Wildhammer dwarves to the heroes of the Alliance, these hatchlings are descendants of the same gryphons ridden by Falstad and his entourage into Grim Batol.', ' '
    UNION ALL SELECT 2008, 519402, NULL, 0, 'Guardian Cub', ' ', 'Still a little clumsy, this tiny winged lion is learning how to be the best mount it can be!', ' '
    UNION ALL SELECT 2009, 254094, NULL, 0, 'Lil\' K.T.', ' ', 'In life, Kel\'Thuzad betrayed the Kirin Tor and created the Cult of the Damned. In death, he serves the Scourge as the Archlich Lord of Naxxramas.', ' '
    UNION ALL SELECT 2010, 254652, NULL, 0, 'Lil\' Ragnaros', ' ', 'It\'s never too soon to summon this tiny aspect of the dread Firelord.', ' '
    UNION ALL SELECT 2011, 254104, NULL, 0, 'Lil\' XT', ' ', 'Modeled after the huge titan prototype in Ulduar, this volatile little construct plays hard with its toys.', ' '
    UNION ALL SELECT 2012, 1411879, NULL, 0, 'Mischief', ' ', 'This ferocious feline followed the fel forces into Azeroth during the Legion\'s return.', ' '
    UNION ALL SELECT 2013, 467893, NULL, 0, 'Moonkin Hatchling', ' ', 'Moonkin are blessed by Elune and spread nature\'s grace wherever they travel. The festive fowls are always in the mood for a dance.', ' '
    UNION ALL SELECT 2014, 467894, NULL, 0, 'Moonkin Hatchling', ' ', 'The distinct roar of the moonkin is one of the most terrifying sounds in nature.', ' '
    UNION ALL SELECT 2015, 328269, NULL, 0, 'Pandaren Monk', ' ', 'The pandaren monk is a fearless traveling companion, constantly training in his art... unless you offer him a drink. He considers it rude to refuse.', ' '
    UNION ALL SELECT 2016, 574806, NULL, 0, 'Soul of the Aspects', ' ', 'The Soul of the Aspects is said to be possessed of mercurial moods ranging from stoic and deliberate to unpredictable and erratic, to loving and deeply pensive.', ' '
    UNION ALL SELECT 2017, 1616893, NULL, 0, 'Twilight', ' ', 'This energetic kitten changes colors depending on its mood.', ' '
    UNION ALL SELECT 2018, 328270, NULL, 0, 'Wind Rider Cub', ' ', 'Thorg No-Legs never paid heed to the old orc saying, \'Don\'t pull a wyvern\'s tail.\'', ' '
    UNION ALL SELECT 2019, 1634262, NULL, 0, 'Shadow', ' ', 'Lost on Argus and overtaken by darkness, this playful fox can shrug off the void just by being by your side.', ' '
    UNION ALL SELECT 2020, 133980, NULL, 0, 'Bananas', ' ', 'Although loath to part with Bananas, Landro realized it would be safer if the pet was far from Booty Bay when his father, King Mukla, discovered he was missing.', ' '
    UNION ALL SELECT 2021, 133838, NULL, 0, 'Dragon Kite', ' ', 'Much quieter than a real dragon.', ' '
    UNION ALL SELECT 2022, 136039, NULL, 0, 'Ethereal Soul-Trader', ' ', 'Ethereal soul-traders will travel with those who can free the essences they need from unruly hosts.', ' '
    UNION ALL SELECT 2023, 136155, NULL, 0, 'Eye of the Legion', ' ', 'Always watching. Always judging.', ' '
    UNION ALL SELECT 2024, 136218, NULL, 0, 'Gregarious Grell', ' ', 'The grell are embodiments of the wild side of nature. Tame ones are very rare.', ' '
    UNION ALL SELECT 2025, 355498, NULL, 0, 'Gusting Grimoire', ' ', 'A fel-tainted tome whose secrets are so terrible and bizarre that its pages have taken on an eerie semblance of life. Found on many a warlock\'s nightstand.', ' '
    UNION ALL SELECT 2026, 132833, NULL, 0, 'Hippogryph Hatchling', ' ', 'After a harpy incursion in Feralas, several hippogryph nesting grounds were attacked. Hundreds of hatchlings were orphaned, and they have been entrusted to the care of the druids on Sardor Isle.', ' '
    UNION ALL SELECT 2027, 254094, NULL, 0, 'Landro\'s Lichling', ' ', 'How the goblin Landro Longshot initially came into possession of the lichling remains a mystery, but he was all too eager to wager it in a game of cards.', ' '
    UNION ALL SELECT 2028, 254104, NULL, 0, 'Landro\'s Lil\' XT', ' ', 'Always \'ready to play,\' Landro\'s Lil\' XT is almost indistinguishable from the original. Prone to tantrums and narcolepsy.', ' '
    UNION ALL SELECT 2029, 132242, NULL, 0, 'Nightsaber Cub', ' ', 'Elune made nightsabers silver and black so they could meld into the shadows on a moonlit night.', ' '
    UNION ALL SELECT 2030, 133920, NULL, 0, 'Purple Puffer', ' ', 'You might think this fish out of water would be a weak opponent... until you see the intensity that lies within its protective bubble.', ' '
    UNION ALL SELECT 2031, 133883, NULL, 0, 'Rocket Chicken', ' ', 'When the Burning Legion invaded Outland, Landro Longshot contributed this design to the war effort. Both the Alliance and Horde passed on production.', ' '
    UNION ALL SELECT 2032, 134931, NULL, 0, 'Sand Scarab', ' ', 'Easily mistaken for a common beetle, the sting of a sand scarab will quickly clear up the misconception should you be unlucky enough to be stung by one.', ' '
    UNION ALL SELECT 2033, 298591, NULL, 0, 'Spectral Tiger Cub', ' ', 'Affectionate and curious, these kittens seem to find the most peculiar hiding places.', ' '
    UNION ALL SELECT 2034, 318523, NULL, 0, 'Tuskarr Kite', ' ', 'Seeing these kites soaring above Northrend\'s shores is a clear sign that tuskarr are nearby.', ' '
    UNION ALL SELECT 2035, 1303199, NULL, 0, 'Baby Winston', ' ', 'An intelligent ape that claims he is from \'the moon\'. Does he mean the White Lady, or the Blue Child?', ' '
    UNION ALL SELECT 2036, 656595, NULL, 0, 'Baneling', ' ', 'A rolling, explosive member of the Zerg swarm, the baneling deals terrible, terrible damage. Very dangerous in close quarters.', ' '
    UNION ALL SELECT 2037, 236191, NULL, 0, 'Core Hound Pup', ' ', 'Found in the Firelands and the Molten Core, core hounds can trace their lineage back to the alpha male, Magmadar.', ' '
    UNION ALL SELECT 2038, 441880, NULL, 0, 'Deathy', ' ', 'Deathwing\'s emergence transformed the whole of Azeroth; not even the ocean-dwelling murlocs were immune to his corrupt influence.', ' '
    UNION ALL SELECT 2039, 952507, NULL, 0, 'Dread Hatchling', ' ', 'The dark wings will cloud and consume the minds of the weak, because they are just so adorable!', ' '
    UNION ALL SELECT 2040, 135128, NULL, 0, 'Fetish Shaman', ' ', 'Fetish shaman are empowered by the spirits of their fallen ancestors. These malevolent spirits are bound to the shaman\'s tribal spear. Control this spear, and you control the shaman.', ' '
    UNION ALL SELECT 2041, 237441, NULL, 0, 'Frosty', ' ', 'Accidentally created when the Lich King\'s deathly powers raised Rimefang from undeath.', ' '
    UNION ALL SELECT 2042, 133784, NULL, 0, 'Golden Pig', ' ', 'This golden pig honors its ancestors by giving its allies good fortune.', ' '
    UNION ALL SELECT 2043, 1065381, NULL, 0, 'Graves', ' ', 'In one invasion of the Haunted Mines, a team of heroes only managed to collect a single skull. The golem that resulted, too small to do much damage to the enemy towers, wandered off into the Nexus, eventually finding its way to Azeroth.', ' '
    UNION ALL SELECT 2044, 1044791, NULL, 0, 'Grommloc', ' ', 'No matter how much he screams, never give him demon blood.', ' '
    UNION ALL SELECT 2045, 656340, NULL, 0, 'Grunty', ' ', 'Only the rarest of murlocs is able to successfully cross dimensional barriers. Fewer still return with the kind of advanced armor and weaponry possessed by Grunty.', ' '
    UNION ALL SELECT 2046, 656557, NULL, 0, 'Gurky', ' ', 'Gurky is a born performer, though she remains elusive, making public appearances only on the rarest of occasions.', ' '
    UNION ALL SELECT 2047, 134134, NULL, 0, 'Jade Tiger', ' ', 'Considered to be lucky, tigers carved of jade are prized, but taming a jade tiger itself is an even greater prize.', ' '
    UNION ALL SELECT 2048, 515993, NULL, 0, 'Klutz\'s Battle Rat', ' ', '', ' '
    UNION ALL SELECT 2049, 1411878, NULL, 0, 'Knight-Captain Murky', ' ', 'A tiny admirer of the Alliance, this courageous murloc made his own sword and shield to slay red-clad foes.', ' '
    UNION ALL SELECT 2050, 1411890, NULL, 0, 'Legionnaire Murky', ' ', 'A proud supporter of the Horde, this tiny murloc left his clutch to seek out blue-clad foes to slay.', ' '
    UNION ALL SELECT 2051, 441880, NULL, 0, 'Lil\' Deathwing', ' ', 'Nations tremble under his shadow - the Destroyer, the one-time Aspect of Earth, and the monster responsible for breaking Azeroth asunder. Now in a convenient travel-size!', ' '
    UNION ALL SELECT 2052, 1129435, NULL, 0, 'Lil\'idan', ' ', '', ' '
    UNION ALL SELECT 2053, 133858, NULL, 0, 'Lucky', ' ', 'Lucky squeals when he\'s angry or when he\'s eating. Either way, you don\'t want to bother him.', ' '
    UNION ALL SELECT 2054, 656128, NULL, 0, 'Lucky Quilen Cub', ' ', 'Offspring of the Imperial Quilen.', ' '
    UNION ALL SELECT 2055, 656558, NULL, 0, 'Lurky', ' ', 'Lurky\'s charming disposition and lively antics are guaranteed to soothe frustration and lighten even the darkest moods.', ' '
    UNION ALL SELECT 2056, 132787, NULL, 0, 'Mini Diablo', ' ', 'AND THE HEAVENS SHALL TREMBLE, AND MAN SHALL WEEP, AND THE END OF DAYS SHALL--wait, why are you so tall?', ' '
    UNION ALL SELECT 2057, 387415, NULL, 0, 'Mini Thor', ' ', 'Powerful artillery of the Terran army. The Thor is always the first one in and the last one out!', ' '
    UNION ALL SELECT 2058, 135277, NULL, 0, 'Mini Tyrael', ' ', '\'I am Justice itself!\'', ' '
    UNION ALL SELECT 2059, 327502, NULL, 0, 'Mr. Chilly', ' ', 'Mr. Chilly\'s appearance evokes a more civilized era, when duelists battled in tuxedos.', ' '
    UNION ALL SELECT 2060, 528288, NULL, 0, 'Murkablo', ' ', 'When you\'re confronting Murkablo or any of the Prime Murlocs, possession of a soulstone is strongly advised.', ' '
    UNION ALL SELECT 2061, 615479, NULL, 0, 'Murkalot', ' ', 'We\'re Crusaders from a fable. We dance whene\'er we\'re able. We do routines and chorus scenes, with footwork impeccable!', ' '
    UNION ALL SELECT 2062, 132834, NULL, 0, 'Murki', ' ', 'Murki is one of the world\'s rarest species of murloc.', ' '
    UNION ALL SELECT 2063, 1129435, NULL, 0, 'Murkidan', ' ', 'After consuming the shin bone of Gul\'dan, this fiesty demon hunter was caged for 10000 years by his brother Murkfurion.', ' '
    UNION ALL SELECT 2064, 135128, NULL, 0, 'Murkimus the Gladiator', ' ', 'Murkimus is the most fearsome of all murloc arena warriors. And for a time, the only one.', ' '
    UNION ALL SELECT 2065, 656556, NULL, 0, 'Murky', ' ', 'Appearances of this beloved and ultra-reclusive murloc are sure to draw a crowd.', ' '
    UNION ALL SELECT 2066, 134539, NULL, 0, 'Netherbite', ' ', '', ' '
    UNION ALL SELECT 2067, 134539, NULL, 0, 'Netherwhelp', ' ', 'Offspring of the nether drakes of Outland, this young dragon is still growing into its role as hunter, protector, and adorable terror of the skies.', ' '
    UNION ALL SELECT 2068, 1129035, NULL, 0, 'Nibbles', ' ', 'This young stalker was easily swayed from Sargeras\' grasp by a handful of Magical Mini-Treats.', ' '
    UNION ALL SELECT 2069, 134399, NULL, 0, 'Onyx Panther', ' ', 'The onyx panther is invisible at night, like a stalking shadow, and disappears with the dawn.', ' '
    UNION ALL SELECT 2070, 132494, NULL, 0, 'Panda Cub', ' ', 'This pint-sized panda cub is highly sought after by adventurers around Azeroth - despite its narcoleptic nature.', ' '
    UNION ALL SELECT 2071, 132498, NULL, 0, 'Poley', ' ', 'This cub shares many traits with its relatives, but it\'s in a league of its own with its singing ability.', ' '
    UNION ALL SELECT 2072, 133786, NULL, 0, 'Silver Pig', ' ', 'Druids think silver pigs have a special bond with golden pigs, as both breeds appeared on Azeroth at the same time.', ' '
    UNION ALL SELECT 2073, 237441, NULL, 0, 'Sleet', ' ', '', ' '
    UNION ALL SELECT 2074, 298591, NULL, 0, 'Spectral Cub', ' ', '', ' '
    UNION ALL SELECT 2075, 134157, NULL, 0, 'Tiny Green Dragon', ' ', 'Legends say that these vibrant emerald beings bring good fortune and safe travels to their owners.', ' '
    UNION ALL SELECT 2076, 134158, NULL, 0, 'Tiny Red Dragon', ' ', 'Said to bring good fortune when spotted in autumn. Known to hide from unfamiliar creatures.', ' '
    UNION ALL SELECT 2077, 370211, NULL, 0, 'Treasure Goblin', ' ', 'Watch your coin purse.', ' '
    UNION ALL SELECT 2078, 134239, NULL, 0, 'Warbot', ' ', 'A fighting robot fueled by delicious red or blue electrolytes.', ' '
    UNION ALL SELECT 2079, 1125916, NULL, 0, 'Zeradar', ' ', 'Infamous psionic battering ram of the Protoss, Zeradar is also the only archon that can utilize psionic storm. Power overwhelming!', ' '
    UNION ALL SELECT 2080, 136217, NULL, 0, 'Zergling', ' ', 'A small, fierce member of the Zerg swarm, the zergling is not to be trifled with. Very dangerous in high numbers.', ' '
    UNION ALL SELECT 2081, 237194, NULL, 0, 'Zipao Tiger', ' ', 'A rarely seen family of tigers, many believe (perhaps incorrectly) that some residual magic or other event is responsible for the unique color.', ' '
) AS src
WHERE NOT EXISTS (
    SELECT 1 FROM `battlepay_display_info` AS existing
    WHERE existing.`DisplayInfoId` = src.`DisplayInfoId`
);

INSERT INTO `battlepay_product` (`ProductID`, `NormalPriceFixedPoint`, `CurrentPriceFixedPoint`, `Type`, `ChoiceType`, `Flags`, `DisplayInfoID`, `ScriptName`, `ClassMask`, `WebsiteType`)
SELECT src.`ProductID`, src.`NormalPriceFixedPoint`, src.`CurrentPriceFixedPoint`, src.`Type`, src.`ChoiceType`, src.`Flags`, src.`DisplayInfoID`, src.`ScriptName`, src.`ClassMask`, src.`WebsiteType`
FROM (
    SELECT 150 AS `ProductID`, 1 AS `NormalPriceFixedPoint`, 1 AS `CurrentPriceFixedPoint`, 0 AS `Type`, 0 AS `ChoiceType`, 0 AS `Flags`, 150 AS `DisplayInfoID`, '' AS `ScriptName`, 0 AS `ClassMask`, 3 AS `WebsiteType`
    UNION ALL SELECT 151, 1, 1, 0, 0, 0, 151, '', 0, 3
    UNION ALL SELECT 152, 1, 1, 0, 0, 0, 152, '', 0, 3
    UNION ALL SELECT 1001, 1, 1, 0, 0, 0, 1001, '', 0, 21
    UNION ALL SELECT 1002, 1, 1, 0, 0, 0, 1002, '', 0, 21
    UNION ALL SELECT 1003, 1, 1, 0, 0, 0, 1003, '', 0, 21
    UNION ALL SELECT 1004, 1, 1, 0, 0, 0, 1004, '', 0, 21
    UNION ALL SELECT 1005, 1, 1, 0, 0, 0, 1005, '', 0, 21
    UNION ALL SELECT 1006, 1, 1, 0, 0, 0, 1006, '', 0, 21
    UNION ALL SELECT 1007, 1, 1, 0, 0, 0, 1007, '', 0, 21
    UNION ALL SELECT 1008, 1, 1, 0, 0, 0, 1008, '', 0, 21
    UNION ALL SELECT 1009, 1, 1, 0, 0, 0, 1009, '', 0, 21
    UNION ALL SELECT 1011, 1, 1, 0, 0, 0, 1011, '', 0, 21
    UNION ALL SELECT 1012, 1, 1, 0, 0, 0, 1012, '', 0, 21
    UNION ALL SELECT 1013, 1, 1, 0, 0, 0, 1013, '', 0, 21
    UNION ALL SELECT 1014, 1, 1, 0, 0, 0, 1014, '', 0, 21
    UNION ALL SELECT 1015, 1, 1, 0, 0, 0, 1015, '', 0, 21
    UNION ALL SELECT 1016, 1, 1, 0, 0, 0, 1016, '', 0, 21
    UNION ALL SELECT 1017, 1, 1, 0, 0, 0, 1017, '', 0, 21
    UNION ALL SELECT 1018, 1, 1, 0, 0, 0, 1018, '', 0, 21
    UNION ALL SELECT 1019, 1, 1, 0, 0, 0, 1019, '', 0, 21
    UNION ALL SELECT 1020, 1, 1, 0, 0, 0, 1020, '', 0, 21
    UNION ALL SELECT 1021, 1, 1, 0, 0, 0, 1021, '', 0, 21
    UNION ALL SELECT 1022, 1, 1, 0, 0, 0, 1022, '', 0, 21
    UNION ALL SELECT 1023, 1, 1, 0, 0, 0, 1023, '', 0, 21
    UNION ALL SELECT 1024, 1, 1, 0, 0, 0, 1024, '', 0, 21
    UNION ALL SELECT 1025, 1, 1, 0, 0, 0, 1025, '', 0, 21
    UNION ALL SELECT 1026, 1, 1, 0, 0, 0, 1026, '', 0, 21
    UNION ALL SELECT 2001, 1, 1, 0, 0, 0, 2001, '', 0, 30
    UNION ALL SELECT 2002, 1, 1, 0, 0, 0, 2002, '', 0, 30
    UNION ALL SELECT 2003, 1, 1, 0, 0, 0, 2003, '', 0, 30
    UNION ALL SELECT 2004, 1, 1, 0, 0, 0, 2004, '', 0, 30
    UNION ALL SELECT 2005, 1, 1, 0, 0, 0, 2005, '', 0, 30
    UNION ALL SELECT 2006, 1, 1, 0, 0, 0, 2006, '', 0, 30
    UNION ALL SELECT 2007, 1, 1, 0, 0, 0, 2007, '', 0, 30
    UNION ALL SELECT 2008, 1, 1, 0, 0, 0, 2008, '', 0, 30
    UNION ALL SELECT 2009, 1, 1, 0, 0, 0, 2009, '', 0, 30
    UNION ALL SELECT 2010, 1, 1, 0, 0, 0, 2010, '', 0, 30
    UNION ALL SELECT 2011, 1, 1, 0, 0, 0, 2011, '', 0, 30
    UNION ALL SELECT 2012, 1, 1, 0, 0, 0, 2012, '', 0, 30
    UNION ALL SELECT 2013, 1, 1, 0, 0, 0, 2013, '', 0, 30
    UNION ALL SELECT 2014, 1, 1, 0, 0, 0, 2014, '', 0, 30
    UNION ALL SELECT 2015, 1, 1, 0, 0, 0, 2015, '', 0, 30
    UNION ALL SELECT 2016, 1, 1, 0, 0, 0, 2016, '', 0, 30
    UNION ALL SELECT 2017, 1, 1, 0, 0, 0, 2017, '', 0, 30
    UNION ALL SELECT 2018, 1, 1, 0, 0, 0, 2018, '', 0, 30
    UNION ALL SELECT 2019, 1, 1, 0, 0, 0, 2019, '', 0, 30
    UNION ALL SELECT 2020, 1, 1, 0, 0, 0, 2020, '', 0, 30
    UNION ALL SELECT 2021, 1, 1, 0, 0, 0, 2021, '', 0, 30
    UNION ALL SELECT 2022, 1, 1, 0, 0, 0, 2022, '', 0, 30
    UNION ALL SELECT 2023, 1, 1, 0, 0, 0, 2023, '', 0, 30
    UNION ALL SELECT 2024, 1, 1, 0, 0, 0, 2024, '', 0, 30
    UNION ALL SELECT 2025, 1, 1, 0, 0, 0, 2025, '', 0, 30
    UNION ALL SELECT 2026, 1, 1, 0, 0, 0, 2026, '', 0, 30
    UNION ALL SELECT 2027, 1, 1, 0, 0, 0, 2027, '', 0, 30
    UNION ALL SELECT 2028, 1, 1, 0, 0, 0, 2028, '', 0, 30
    UNION ALL SELECT 2029, 1, 1, 0, 0, 0, 2029, '', 0, 30
    UNION ALL SELECT 2030, 1, 1, 0, 0, 0, 2030, '', 0, 30
    UNION ALL SELECT 2031, 1, 1, 0, 0, 0, 2031, '', 0, 30
    UNION ALL SELECT 2032, 1, 1, 0, 0, 0, 2032, '', 0, 30
    UNION ALL SELECT 2033, 1, 1, 0, 0, 0, 2033, '', 0, 30
    UNION ALL SELECT 2034, 1, 1, 0, 0, 0, 2034, '', 0, 30
    UNION ALL SELECT 2035, 1, 1, 0, 0, 0, 2035, '', 0, 30
    UNION ALL SELECT 2036, 1, 1, 0, 0, 0, 2036, '', 0, 30
    UNION ALL SELECT 2037, 1, 1, 0, 0, 0, 2037, '', 0, 30
    UNION ALL SELECT 2038, 1, 1, 0, 0, 0, 2038, '', 0, 30
    UNION ALL SELECT 2039, 1, 1, 0, 0, 0, 2039, '', 0, 30
    UNION ALL SELECT 2040, 1, 1, 0, 0, 0, 2040, '', 0, 30
    UNION ALL SELECT 2041, 1, 1, 0, 0, 0, 2041, '', 0, 30
    UNION ALL SELECT 2042, 1, 1, 0, 0, 0, 2042, '', 0, 30
    UNION ALL SELECT 2043, 1, 1, 0, 0, 0, 2043, '', 0, 30
    UNION ALL SELECT 2044, 1, 1, 0, 0, 0, 2044, '', 0, 30
    UNION ALL SELECT 2045, 1, 1, 0, 0, 0, 2045, '', 0, 30
    UNION ALL SELECT 2046, 1, 1, 0, 0, 0, 2046, '', 0, 30
    UNION ALL SELECT 2047, 1, 1, 0, 0, 0, 2047, '', 0, 30
    UNION ALL SELECT 2048, 1, 1, 0, 0, 0, 2048, '', 0, 30
    UNION ALL SELECT 2049, 1, 1, 0, 0, 0, 2049, '', 0, 30
    UNION ALL SELECT 2050, 1, 1, 0, 0, 0, 2050, '', 0, 30
    UNION ALL SELECT 2051, 1, 1, 0, 0, 0, 2051, '', 0, 30
    UNION ALL SELECT 2052, 1, 1, 0, 0, 0, 2052, '', 0, 30
    UNION ALL SELECT 2053, 1, 1, 0, 0, 0, 2053, '', 0, 30
    UNION ALL SELECT 2054, 1, 1, 0, 0, 0, 2054, '', 0, 30
    UNION ALL SELECT 2055, 1, 1, 0, 0, 0, 2055, '', 0, 30
    UNION ALL SELECT 2056, 1, 1, 0, 0, 0, 2056, '', 0, 30
    UNION ALL SELECT 2057, 1, 1, 0, 0, 0, 2057, '', 0, 30
    UNION ALL SELECT 2058, 1, 1, 0, 0, 0, 2058, '', 0, 30
    UNION ALL SELECT 2059, 1, 1, 0, 0, 0, 2059, '', 0, 30
    UNION ALL SELECT 2060, 1, 1, 0, 0, 0, 2060, '', 0, 30
    UNION ALL SELECT 2061, 1, 1, 0, 0, 0, 2061, '', 0, 30
    UNION ALL SELECT 2062, 1, 1, 0, 0, 0, 2062, '', 0, 30
    UNION ALL SELECT 2063, 1, 1, 0, 0, 0, 2063, '', 0, 30
    UNION ALL SELECT 2064, 1, 1, 0, 0, 0, 2064, '', 0, 30
    UNION ALL SELECT 2065, 1, 1, 0, 0, 0, 2065, '', 0, 30
    UNION ALL SELECT 2066, 1, 1, 0, 0, 0, 2066, '', 0, 30
    UNION ALL SELECT 2067, 1, 1, 0, 0, 0, 2067, '', 0, 30
    UNION ALL SELECT 2068, 1, 1, 0, 0, 0, 2068, '', 0, 30
    UNION ALL SELECT 2069, 1, 1, 0, 0, 0, 2069, '', 0, 30
    UNION ALL SELECT 2070, 1, 1, 0, 0, 0, 2070, '', 0, 30
    UNION ALL SELECT 2071, 1, 1, 0, 0, 0, 2071, '', 0, 30
    UNION ALL SELECT 2072, 1, 1, 0, 0, 0, 2072, '', 0, 30
    UNION ALL SELECT 2073, 1, 1, 0, 0, 0, 2073, '', 0, 30
    UNION ALL SELECT 2074, 1, 1, 0, 0, 0, 2074, '', 0, 30
    UNION ALL SELECT 2075, 1, 1, 0, 0, 0, 2075, '', 0, 30
    UNION ALL SELECT 2076, 1, 1, 0, 0, 0, 2076, '', 0, 30
    UNION ALL SELECT 2077, 1, 1, 0, 0, 0, 2077, '', 0, 30
    UNION ALL SELECT 2078, 1, 1, 0, 0, 0, 2078, '', 0, 30
    UNION ALL SELECT 2079, 1, 1, 0, 0, 0, 2079, '', 0, 30
    UNION ALL SELECT 2080, 1, 1, 0, 0, 0, 2080, '', 0, 30
    UNION ALL SELECT 2081, 1, 1, 0, 0, 0, 2081, '', 0, 30
) AS src
WHERE NOT EXISTS (
    SELECT 1 FROM `battlepay_product` AS existing
    WHERE existing.`ProductID` = src.`ProductID`
);

INSERT INTO `battlepay_product_group` (`GroupID`, `Name`, `IconFileDataID`, `DisplayType`, `Ordering`)
SELECT src.`GroupID`, src.`Name`, src.`IconFileDataID`, src.`DisplayType`, src.`Ordering`
FROM (
    SELECT 1 AS `GroupID`, 'Mounts' AS `Name`, 853211 AS `IconFileDataID`, 0 AS `DisplayType`, 1 AS `Ordering`
    UNION ALL SELECT 2, 'Battle Pets', 613074, 0, 2
) AS src
WHERE NOT EXISTS (
    SELECT 1 FROM `battlepay_product_group` AS existing
    WHERE existing.`GroupID` = src.`GroupID`
);

INSERT INTO `battlepay_product_item` (`ID`, `ProductID`, `ItemID`, `Quantity`, `DisplayID`, `PetResult`)
SELECT src.`ID`, src.`ProductID`, src.`ItemID`, src.`Quantity`, src.`DisplayID`, src.`PetResult`
FROM (
    SELECT 150 AS `ID`, 150 AS `ProductID`, 103557 AS `ItemID`, 1 AS `Quantity`, 0 AS `DisplayID`, 0 AS `PetResult`
    UNION ALL SELECT 151, 151, 86574, 1, 0, 0
    UNION ALL SELECT 152, 152, 128312, 1, 0, 0
    UNION ALL SELECT 1001, 1001, 95341, 1, 0, 0
    UNION ALL SELECT 1002, 1002, 54811, 1, 0, 0
    UNION ALL SELECT 1003, 1003, 97989, 1, 0, 0
    UNION ALL SELECT 1004, 1004, 112327, 1, 0, 0
    UNION ALL SELECT 1005, 1005, 78924, 1, 0, 0
    UNION ALL SELECT 1006, 1006, 107951, 1, 0, 0
    UNION ALL SELECT 1007, 1007, 147901, 1, 0, 0
    UNION ALL SELECT 1008, 1008, 122469, 1, 0, 0
    UNION ALL SELECT 1009, 1009, 92724, 1, 0, 0
    UNION ALL SELECT 1011, 1011, 112326, 1, 0, 0
    UNION ALL SELECT 1012, 1012, 69846, 1, 0, 0
    UNION ALL SELECT 1013, 1013, 23720, 1, 0, 0
    UNION ALL SELECT 1014, 1014, 72575, 1, 0, 0
    UNION ALL SELECT 1015, 1015, 43599, 1, 0, 0
    UNION ALL SELECT 1016, 1016, 118515, 1, 0, 0
    UNION ALL SELECT 1017, 1017, 109013, 1, 0, 0
    UNION ALL SELECT 1018, 1018, 106246, 1, 0, 0
    UNION ALL SELECT 1019, 1019, 98618, 1, 0, 0
    UNION ALL SELECT 1020, 1020, 128425, 1, 0, 0
    UNION ALL SELECT 1021, 1021, 85870, 1, 0, 0
    UNION ALL SELECT 1022, 1022, 83086, 1, 0, 0
    UNION ALL SELECT 1023, 1023, 143631, 1, 0, 0
    UNION ALL SELECT 1024, 1024, 83087, 1, 0, 0
    UNION ALL SELECT 1025, 1025, 37719, 1, 0, 0
    UNION ALL SELECT 1026, 1026, 54860, 1, 0, 0
    UNION ALL SELECT 2001, 2001, 74402, 1, 0, 0
    UNION ALL SELECT 2002, 2002, 88807, 1, 0, 0
    UNION ALL SELECT 2003, 2003, 71488, 1, 0, 0
    UNION ALL SELECT 2004, 2004, 85283, 1, 0, 0
    UNION ALL SELECT 2005, 2005, 53623, 1, 0, 0
    UNION ALL SELECT 2006, 2006, 68267, 1, 0, 0
    UNION ALL SELECT 2007, 2007, 36908, 1, 0, 0
    UNION ALL SELECT 2008, 2008, 53283, 1, 0, 0
    UNION ALL SELECT 2009, 2009, 36979, 1, 0, 0
    UNION ALL SELECT 2010, 2010, 51600, 1, 0, 0
    UNION ALL SELECT 2011, 2011, 40703, 1, 0, 0
    UNION ALL SELECT 2012, 2012, 113527, 1, 0, 0
    UNION ALL SELECT 2013, 2013, 51601, 1, 0, 0
    UNION ALL SELECT 2014, 2014, 51649, 1, 0, 0
    UNION ALL SELECT 2015, 2015, 36911, 1, 0, 0
    UNION ALL SELECT 2016, 2016, 58163, 1, 0, 0
    UNION ALL SELECT 2017, 2017, 122033, 1, 0, 0
    UNION ALL SELECT 2018, 2018, 36909, 1, 0, 0
    UNION ALL SELECT 2019, 2019, 123650, 1, 0, 0
    UNION ALL SELECT 2020, 2020, 23234, 1, 0, 0
    UNION ALL SELECT 2021, 2021, 25110, 1, 0, 0
    UNION ALL SELECT 2022, 2022, 27914, 1, 0, 0
    UNION ALL SELECT 2023, 2023, 59020, 1, 0, 0
    UNION ALL SELECT 2024, 2024, 54730, 1, 0, 0
    UNION ALL SELECT 2025, 2025, 69208, 1, 0, 0
    UNION ALL SELECT 2026, 2026, 17255, 1, 0, 0
    UNION ALL SELECT 2027, 2027, 52343, 1, 0, 0
    UNION ALL SELECT 2028, 2028, 50468, 1, 0, 0
    UNION ALL SELECT 2029, 2029, 52344, 1, 0, 0
    UNION ALL SELECT 2030, 2030, 54383, 1, 0, 0
    UNION ALL SELECT 2031, 2031, 25109, 1, 0, 0
    UNION ALL SELECT 2032, 2032, 54745, 1, 0, 0
    UNION ALL SELECT 2033, 2033, 36511, 1, 0, 0
    UNION ALL SELECT 2034, 2034, 36482, 1, 0, 0
    UNION ALL SELECT 2035, 2035, 103159, 1, 0, 0
    UNION ALL SELECT 2036, 2036, 66984, 1, 0, 0
    UNION ALL SELECT 2037, 2037, 36871, 1, 0, 0
    UNION ALL SELECT 2038, 2038, 51122, 1, 0, 0
    UNION ALL SELECT 2039, 2039, 77137, 1, 0, 0
    UNION ALL SELECT 2040, 2040, 56266, 1, 0, 0
    UNION ALL SELECT 2041, 2041, 28883, 1, 0, 0
    UNION ALL SELECT 2042, 2042, 25146, 1, 0, 0
    UNION ALL SELECT 2043, 2043, 91226, 1, 0, 0
    UNION ALL SELECT 2044, 2044, 88805, 1, 0, 0
    UNION ALL SELECT 2045, 2045, 34694, 1, 0, 0
    UNION ALL SELECT 2046, 2046, 16069, 1, 0, 0
    UNION ALL SELECT 2047, 2047, 34930, 1, 0, 0
    UNION ALL SELECT 2048, 2048, 119343, 1, 0, 0
    UNION ALL SELECT 2049, 2049, 113983, 1, 0, 0
    UNION ALL SELECT 2050, 2050, 113984, 1, 0, 0
    UNION ALL SELECT 2051, 2051, 46896, 1, 0, 0
    UNION ALL SELECT 2052, 2052, 105841, 1, 0, 0
    UNION ALL SELECT 2053, 2053, 23198, 1, 0, 0
    UNION ALL SELECT 2054, 2054, 63832, 1, 0, 0
    UNION ALL SELECT 2055, 2055, 15358, 1, 0, 0
    UNION ALL SELECT 2056, 2056, 11326, 1, 0, 0
    UNION ALL SELECT 2057, 2057, 42078, 1, 0, 0
    UNION ALL SELECT 2058, 2058, 29089, 1, 0, 0
    UNION ALL SELECT 2059, 2059, 29726, 1, 0, 0
    UNION ALL SELECT 2060, 2060, 54438, 1, 0, 0
    UNION ALL SELECT 2061, 2061, 74405, 1, 0, 0
    UNION ALL SELECT 2062, 2062, 15361, 1, 0, 0
    UNION ALL SELECT 2063, 2063, 85009, 1, 0, 0
    UNION ALL SELECT 2064, 2064, 33578, 1, 0, 0
    UNION ALL SELECT 2065, 2065, 15186, 1, 0, 0
    UNION ALL SELECT 2066, 2066, 66543, 1, 0, 0
    UNION ALL SELECT 2067, 2067, 18381, 1, 0, 0
    UNION ALL SELECT 2068, 2068, 95841, 1, 0, 0
    UNION ALL SELECT 2069, 2069, 35468, 1, 0, 0
    UNION ALL SELECT 2070, 2070, 11325, 1, 0, 0
    UNION ALL SELECT 2071, 2071, 16456, 1, 0, 0
    UNION ALL SELECT 2072, 2072, 25147, 1, 0, 0
    UNION ALL SELECT 2073, 2073, 66996, 1, 0, 0
    UNION ALL SELECT 2074, 2074, 68502, 1, 0, 0
    UNION ALL SELECT 2075, 2075, 14755, 1, 0, 0
    UNION ALL SELECT 2076, 2076, 14756, 1, 0, 0
    UNION ALL SELECT 2077, 2077, 74413, 1, 0, 0
    UNION ALL SELECT 2078, 2078, 34587, 1, 0, 0
    UNION ALL SELECT 2079, 2079, 71655, 1, 0, 0
    UNION ALL SELECT 2080, 2080, 11327, 1, 0, 0
    UNION ALL SELECT 2081, 2081, 36910, 1, 0, 0
) AS src
WHERE NOT EXISTS (
    SELECT 1 FROM `battlepay_product_item` AS existing
    WHERE existing.`ID` = src.`ID`
);

INSERT INTO `battlepay_shop_entry` (`EntryID`, `GroupID`, `ProductID`, `Ordering`, `Flags`, `BannerType`, `DisplayInfoID`)
SELECT src.`EntryID`, src.`GroupID`, src.`ProductID`, src.`Ordering`, src.`Flags`, src.`BannerType`, src.`DisplayInfoID`
FROM (
    SELECT 150 AS `EntryID`, 10 AS `GroupID`, 150 AS `ProductID`, 150 AS `Ordering`, 0 AS `Flags`, 0 AS `BannerType`, 150 AS `DisplayInfoID`
    UNION ALL SELECT 151, 10, 151, 151, 0, 0, 151
    UNION ALL SELECT 152, 10, 152, 152, 0, 0, 152
    UNION ALL SELECT 1001, 1, 1001, 1001, 0, 0, 1001
    UNION ALL SELECT 1002, 1, 1002, 1002, 0, 0, 1002
    UNION ALL SELECT 1003, 1, 1003, 1003, 0, 0, 1003
    UNION ALL SELECT 1004, 1, 1004, 1004, 0, 0, 1004
    UNION ALL SELECT 1005, 1, 1005, 1005, 0, 0, 1005
    UNION ALL SELECT 1006, 1, 1006, 1006, 0, 0, 1006
    UNION ALL SELECT 1007, 1, 1007, 1007, 0, 0, 1007
    UNION ALL SELECT 1008, 1, 1008, 1008, 0, 0, 1008
    UNION ALL SELECT 1009, 1, 1009, 1009, 0, 0, 1009
    UNION ALL SELECT 1011, 1, 1011, 1011, 0, 0, 1011
    UNION ALL SELECT 1012, 1, 1012, 1012, 0, 0, 1012
    UNION ALL SELECT 1013, 1, 1013, 1013, 0, 0, 1013
    UNION ALL SELECT 1014, 1, 1014, 1014, 0, 0, 1014
    UNION ALL SELECT 1015, 1, 1015, 1015, 0, 0, 1015
    UNION ALL SELECT 1016, 1, 1016, 1016, 0, 0, 1016
    UNION ALL SELECT 1017, 1, 1017, 1017, 0, 0, 1017
    UNION ALL SELECT 1018, 1, 1018, 1018, 0, 0, 1018
    UNION ALL SELECT 1019, 1, 1019, 1019, 0, 0, 1019
    UNION ALL SELECT 1020, 1, 1020, 1020, 0, 0, 1020
    UNION ALL SELECT 1021, 1, 1021, 1021, 0, 0, 1021
    UNION ALL SELECT 1022, 1, 1022, 1022, 0, 0, 1022
    UNION ALL SELECT 1023, 1, 1023, 1023, 0, 0, 1023
    UNION ALL SELECT 1024, 1, 1024, 1024, 0, 0, 1024
    UNION ALL SELECT 1025, 1, 1025, 1025, 0, 0, 1025
    UNION ALL SELECT 1026, 1, 1026, 1026, 0, 0, 1026
    UNION ALL SELECT 2001, 2, 2001, 2001, 0, 0, 2001
    UNION ALL SELECT 2002, 2, 2002, 2002, 0, 0, 2002
    UNION ALL SELECT 2003, 2, 2003, 2003, 0, 0, 2003
    UNION ALL SELECT 2004, 2, 2004, 2004, 0, 0, 2004
    UNION ALL SELECT 2005, 2, 2005, 2005, 0, 0, 2005
    UNION ALL SELECT 2006, 2, 2006, 2006, 0, 0, 2006
    UNION ALL SELECT 2007, 2, 2007, 2007, 0, 0, 2007
    UNION ALL SELECT 2008, 2, 2008, 2008, 0, 0, 2008
    UNION ALL SELECT 2009, 2, 2009, 2009, 0, 0, 2009
    UNION ALL SELECT 2010, 2, 2010, 2010, 0, 0, 2010
    UNION ALL SELECT 2011, 2, 2011, 2011, 0, 0, 2011
    UNION ALL SELECT 2012, 2, 2012, 2012, 0, 0, 2012
    UNION ALL SELECT 2013, 2, 2013, 2013, 0, 0, 2013
    UNION ALL SELECT 2014, 2, 2014, 2014, 0, 0, 2014
    UNION ALL SELECT 2015, 2, 2015, 2015, 0, 0, 2015
    UNION ALL SELECT 2016, 2, 2016, 2016, 0, 0, 2016
    UNION ALL SELECT 2017, 2, 2017, 2017, 0, 0, 2017
    UNION ALL SELECT 2018, 2, 2018, 2018, 0, 0, 2018
    UNION ALL SELECT 2019, 2, 2019, 2019, 0, 0, 2019
    UNION ALL SELECT 2020, 2, 2020, 2020, 0, 0, 2020
    UNION ALL SELECT 2021, 2, 2021, 2021, 0, 0, 2021
    UNION ALL SELECT 2022, 2, 2022, 2022, 0, 0, 2022
    UNION ALL SELECT 2023, 2, 2023, 2023, 0, 0, 2023
    UNION ALL SELECT 2024, 2, 2024, 2024, 0, 0, 2024
    UNION ALL SELECT 2025, 2, 2025, 2025, 0, 0, 2025
    UNION ALL SELECT 2026, 2, 2026, 2026, 0, 0, 2026
    UNION ALL SELECT 2027, 2, 2027, 2027, 0, 0, 2027
    UNION ALL SELECT 2028, 2, 2028, 2028, 0, 0, 2028
    UNION ALL SELECT 2029, 2, 2029, 2029, 0, 0, 2029
    UNION ALL SELECT 2030, 2, 2030, 2030, 0, 0, 2030
    UNION ALL SELECT 2031, 2, 2031, 2031, 0, 0, 2031
    UNION ALL SELECT 2032, 2, 2032, 2032, 0, 0, 2032
    UNION ALL SELECT 2033, 2, 2033, 2033, 0, 0, 2033
    UNION ALL SELECT 2034, 2, 2034, 2034, 0, 0, 2034
    UNION ALL SELECT 2035, 2, 2035, 2035, 0, 0, 2035
    UNION ALL SELECT 2036, 2, 2036, 2036, 0, 0, 2036
    UNION ALL SELECT 2037, 2, 2037, 2037, 0, 0, 2037
    UNION ALL SELECT 2038, 2, 2038, 2038, 0, 0, 2038
    UNION ALL SELECT 2039, 2, 2039, 2039, 0, 0, 2039
    UNION ALL SELECT 2040, 2, 2040, 2040, 0, 0, 2040
    UNION ALL SELECT 2041, 2, 2041, 2041, 0, 0, 2041
    UNION ALL SELECT 2042, 2, 2042, 2042, 0, 0, 2042
    UNION ALL SELECT 2043, 2, 2043, 2043, 0, 0, 2043
    UNION ALL SELECT 2044, 2, 2044, 2044, 0, 0, 2044
    UNION ALL SELECT 2045, 2, 2045, 2045, 0, 0, 2045
    UNION ALL SELECT 2046, 2, 2046, 2046, 0, 0, 2046
    UNION ALL SELECT 2047, 2, 2047, 2047, 0, 0, 2047
    UNION ALL SELECT 2048, 2, 2048, 2048, 0, 0, 2048
    UNION ALL SELECT 2049, 2, 2049, 2049, 0, 0, 2049
    UNION ALL SELECT 2050, 2, 2050, 2050, 0, 0, 2050
    UNION ALL SELECT 2051, 2, 2051, 2051, 0, 0, 2051
    UNION ALL SELECT 2052, 2, 2052, 2052, 0, 0, 2052
    UNION ALL SELECT 2053, 2, 2053, 2053, 0, 0, 2053
    UNION ALL SELECT 2054, 2, 2054, 2054, 0, 0, 2054
    UNION ALL SELECT 2055, 2, 2055, 2055, 0, 0, 2055
    UNION ALL SELECT 2056, 2, 2056, 2056, 0, 0, 2056
    UNION ALL SELECT 2057, 2, 2057, 2057, 0, 0, 2057
    UNION ALL SELECT 2058, 2, 2058, 2058, 0, 0, 2058
    UNION ALL SELECT 2059, 2, 2059, 2059, 0, 0, 2059
    UNION ALL SELECT 2060, 2, 2060, 2060, 0, 0, 2060
    UNION ALL SELECT 2061, 2, 2061, 2061, 0, 0, 2061
    UNION ALL SELECT 2062, 2, 2062, 2062, 0, 0, 2062
    UNION ALL SELECT 2063, 2, 2063, 2063, 0, 0, 2063
    UNION ALL SELECT 2064, 2, 2064, 2064, 0, 0, 2064
    UNION ALL SELECT 2065, 2, 2065, 2065, 0, 0, 2065
    UNION ALL SELECT 2066, 2, 2066, 2066, 0, 0, 2066
    UNION ALL SELECT 2067, 2, 2067, 2067, 0, 0, 2067
    UNION ALL SELECT 2068, 2, 2068, 2068, 0, 0, 2068
    UNION ALL SELECT 2069, 2, 2069, 2069, 0, 0, 2069
    UNION ALL SELECT 2070, 2, 2070, 2070, 0, 0, 2070
    UNION ALL SELECT 2071, 2, 2071, 2071, 0, 0, 2071
    UNION ALL SELECT 2072, 2, 2072, 2072, 0, 0, 2072
    UNION ALL SELECT 2073, 2, 2073, 2073, 0, 0, 2073
    UNION ALL SELECT 2074, 2, 2074, 2074, 0, 0, 2074
    UNION ALL SELECT 2075, 2, 2075, 2075, 0, 0, 2075
    UNION ALL SELECT 2076, 2, 2076, 2076, 0, 0, 2076
    UNION ALL SELECT 2077, 2, 2077, 2077, 0, 0, 2077
    UNION ALL SELECT 2078, 2, 2078, 2078, 0, 0, 2078
    UNION ALL SELECT 2079, 2, 2079, 2079, 0, 0, 2079
    UNION ALL SELECT 2080, 2, 2080, 2080, 0, 0, 2080
    UNION ALL SELECT 2081, 2, 2081, 2081, 0, 0, 2081
) AS src
WHERE NOT EXISTS (
    SELECT 1 FROM `battlepay_shop_entry` AS existing
    WHERE existing.`EntryID` = src.`EntryID`
);

UPDATE `battlepay_display_info`
SET `CreatureDisplayInfoID` = 1033987
WHERE `DisplayInfoId` = 100;

UPDATE `battlepay_display_info`
SET `CreatureDisplayInfoID` = 1408997
WHERE `DisplayInfoId` = 109;

UPDATE `battlepay_product_group`
SET `IconFileDataID` = 1033988
WHERE `GroupID` = 10;

COMMIT;
