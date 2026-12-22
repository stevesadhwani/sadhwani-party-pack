"""Generate deterministic, open-ended party prompts. No external dependencies."""
import json
from pathlib import Path

def lines(block):
    return [s.strip() for s in block.strip().splitlines() if s.strip()]

# Every picture prompt describes a situation, reaction or vibe, rather than
# prescribing the subjects that must appear in the submitted picture.
picture_settings = lines("""
at the doctor's office
at the dentist
at a wedding
at a funeral
at a family reunion
at a birthday party
at a retirement party
at a baby shower
at a graduation
at a school dance
at a job interview
at a first date
at a fancy restaurant
at a buffet
at a drive-through
at a coffee shop
at a grocery store
at a yard sale
at an airport
on an airplane
on a road trip
in a hotel lobby
in a hotel room
on a cruise ship
at the beach
at a water park
at an amusement park
at a campsite
at a picnic
at a zoo
at a museum
at an aquarium
at a movie theater
at a concert
at an art gallery
at a sports game
at a bowling alley
at a gym
at a yoga class
at a spa
at a hair salon
at a barbershop
at a car dealership
at a mechanic's shop
at a gas station
at a library
at a book club
at a school assembly
in a classroom
in a college dorm
in a group project
at a science fair
at a talent show
at a spelling bee
at a neighborhood meeting
at a holiday dinner
on Christmas morning
at Thanksgiving dinner
at a costume party
at a New Year's Eve party
at a barbecue
at a potluck
at a game night
at a sleepover
at a karaoke night
at a dance lesson
at a cooking class
at a farmer's market
at a shopping mall
at a thrift store
at a flea market
at a furniture store
at a hardware store
at a pet store
at a vet's office
at a train station
on a bus
in an elevator
in a waiting room
at a laundromat
at the DMV
at a bank
at a company meeting
at a work party
at a job orientation
on the first day of work
on the first day of school
on a video call
at a photography studio
at a magic show
at a comedy show
at a parade
at a county fair
at a carnival
at a pumpkin patch
at a haunted house
at a ski resort
at a swimming pool
at a fishing tournament
at a golf course
at a pickleball court
at a dance recital
at a wedding rehearsal
at a tourist attraction
at a national park
at a bed and breakfast
at a breakfast buffet
at a cooking competition
at a trivia night
at a surprise party
at an open house
at an awards ceremony
at a press conference
at a neighborhood block party
at a restaurant opening
at a food festival
at a flea market
at a charity auction
at a family vacation rental
at a theme park
at a convention
at a reunion dinner
at a housewarming party
at a summer camp
""")
picture_frames = lines("""
Something you absolutely do not want to see {where}.
Something that would make everyone go silent {where}.
Something that would make you leave immediately {where}.
Something that would be impossible to explain {where}.
Something that would make you laugh at the worst possible moment {where}.
Something that would get you politely asked to leave {where}.
The most embarrassing thing that could happen {where}.
The most unexpectedly wholesome sight {where}.
The moment everything went terribly wrong {where}.
Something you would never admit happened {where}.
Something that would make you take a photo and send it to the family group chat {where}.
Something that would instantly ruin the mood {where}.
Something that would make you question every decision that led you {where}.
The worst possible first impression {where}.
Something that would make an innocent person look suspicious {where}.
Something no one would believe you saw {where}.
The moment someone realized they were in the wrong place {where}.
Something that looks perfectly normal until you look closer {where}.
Something that would make you ask to speak to the manager {where}.
Something that would make you pretend you didn't see anything {where}.
""")
picture_extra=lines("""
Something you don't want to walk in on your parents doing.
Something you would never want in the background of a family photo.
The world's least impressive flex.
The worst thing to discover under your bed.
Something that captures the feeling of waking up five minutes before your alarm.
A picture that says "I'm never doing that again."
Something you would see in the world's worst Airbnb.
Something that would immediately make you regret checking your doorbell camera.
The last thing you want to see when you open the fridge.
The saddest possible birthday surprise.
Something that looks illegal but probably isn't.
Something worth putting on a family Christmas card for all the wrong reasons.
An image that belongs in a very awkward apology text.
A picture that would make you reconsider an online purchase.
Something that looks like it came from a failed school project.
The worst possible name for a restaurant, captured in an image.
Something that makes you question humanity.
Something that feels like a major accomplishment to absolutely nobody.
The most unnecessary invention imaginable.
A picture that says "the instructions were unclear."
Something no one wants their grandparents to discover.
Something that represents the exact moment you knew you messed up.
An image that deserves its own warning label.
Something you would never want to find in your suitcase.
A picture that explains why you're not invited back.
The worst possible thing to receive as a wedding gift.
Something you would buy only at 2 a.m.
The most dramatic reaction to a minor inconvenience.
The world's worst attempt at looking professional.
Something that feels like a very expensive mistake.
A picture that represents your family group chat.
Something that belongs in the museum of terrible ideas.
The most suspicious thing to find in your sock drawer.
Something you would absolutely not want to show your boss.
A photo that could be used to explain Monday mornings.
Something that makes you proud and ashamed at the same time.
Something you would see in a nightmare about hosting a dinner party.
Something that would be a terrible profile picture.
The most unconvincing excuse for being late.
A picture that could ruin a perfectly good vacation.
The worst possible surprise in a gift bag.
Something that makes you say "well, that's one way to do it."
Something that should never appear on a menu.
A picture that screams "I'm getting too old for this."
Something that would be disturbing to discover in a lost-and-found box.
Something that would make a great headline in a very small town.
The strangest thing to brag about.
Something that would make you lose trust in your GPS.
Something you would definitely not want your neighbors to see.
A picture that sums up an awkward family tradition.
Something that feels like a terrible life hack.
The worst way to announce exciting news.
A picture that could convince someone not to go on vacation.
Something that would make you regret opening a package.
Something that should be the mascot of bad decisions.
Something that would make your childhood self very disappointed.
Something you would never expect to become a collectible.
An image that captures the feeling of pretending to understand something.
Something that would deserve a one-star review.
Something that should never be found in a wedding album.
The perfect visual explanation of buyer's remorse.
Something that makes an ordinary day feel like a reality show.
A photo that would make you immediately turn off a video call.
Something you would not want a stranger to hand you.
Something that looks like a very ill-advised shortcut.
Something that would be surprisingly difficult to bring up in conversation.
A picture that captures the feeling of winning an argument in the shower.
The least impressive thing to find in a treasure chest.
Something that would make you question a friend's judgment.
The best possible visual for a very bad excuse.
""")
picture = picture_extra + [f.format(where=w) for w in picture_settings for f in picture_frames]

# Good Answer! is for punchlines, excuses, dialogue and absurd ideas.
# The settings are shared with Picture This, but these templates are word-first.
answer_frames = lines("""
The worst thing you could say {where}.
The most ridiculous excuse for being late {where}.
Something you definitely should not announce over a loudspeaker {where}.
The funniest reason someone would get kicked out {where}.
The least reassuring thing an employee could tell you {where}.
Something you would never want to find written on a sign {where}.
A completely unnecessary rule someone could invent {where}.
The most embarrassing thing to accidentally say out loud {where}.
A terrible piece of advice to give someone {where}.
A ridiculous award someone could win {where}.
The most awkward question a stranger could ask you {where}.
The worst thing to overhear two people whispering {where}.
Something that should absolutely not be offered as a complimentary service {where}.
The strangest thing to brag about {where}.
The most absurd thing someone could try to sell you {where}.
A sentence that would instantly make everyone stop talking {where}.
The most useless item to bring with you {where}.
The funniest thing to put on a warning label {where}.
Something that would make you ask for a refund {where}.
The worst possible icebreaker {where}.
A ridiculous conspiracy theory someone might invent {where}.
A terrible nickname to earn {where}.
A wildly inappropriate motivational slogan {where}.
The most unconvincing explanation for making a mess {where}.
""")
answer_extra = lines("""
Something you don't want to hear your doctor say.
Something you don't want to walk in on your parents doing.
The worst possible thing to say after someone proposes.
A ridiculous reason to call in sick.
The name of a terrible new fast-food chain.
The most suspicious name for a children's cereal.
The title of a movie no one should ever make.
The worst thing to say while getting pulled over.
The most useless talent to put on a resume.
A bad slogan for a funeral home.
The last thing you want a pilot to announce.
An awkward thing to yell during a moment of silence.
A terrible name for a family board game.
The worst excuse for forgetting someone's birthday.
A warning label that should be on your family group chat.
Something you should never use as a pickup line.
The least romantic thing to write on a Valentine's card.
A new Olympic sport that would be humiliating to compete in.
A product that definitely should not have an extended warranty.
A terrible name for a toothpaste flavor.
A very disappointing fortune to find in a fortune cookie.
The name of a theme park nobody would visit.
A terrible thing to hear when opening a Christmas present.
The worst text you could send to the wrong number.
The weirdest thing to list as a personal achievement.
A ridiculous thing to have a world record for.
A first-date question guaranteed to end the date.
A new law that would make family dinners chaos.
A terrible slogan for a dating app.
The worst thing to discover about your Airbnb host.
The most ridiculous thing to ask a genie for.
Something that should never be a job interview question.
A terrible new flavor of ice cream.
The name of a holiday nobody asked for.
A strangely specific reason to be banned from a buffet.
A terrible motto for a gym.
A hilariously bad secret identity for a superhero.
An unlikely thing to find on a pirate's treasure map.
A reality TV show your family would accidentally star in.
A bad way to announce your retirement.
A sentence that would get you uninvited from Thanksgiving.
The most awkward thing to put in a wedding speech.
A product whose name sounds like a warning.
The worst possible caption for a family photograph.
A weird thing to put in an automatic email reply.
A painfully honest hotel review.
A terrible reason to set an alarm for 3 a.m.
A new feature that would make a smartphone worse.
An award your pet would win if it had a trophy cabinet.
The worst possible last words of a magician.
A ridiculous thing to argue with your GPS about.
A suspicious thing to include in a grocery delivery.
A very bad way to motivate a sports team.
A terrible name for a perfume.
A weird service to offer door-to-door.
A ridiculously bad children's book title.
Something a terrible therapist would say.
The worst thing to write on a name tag.
A bizarre reason to get a standing ovation.
A title for the autobiography of someone who has done absolutely nothing.
An unnecessary piece of technology for the bathroom.
The worst possible theme for a surprise birthday party.
The most embarrassing thing to accidentally put on a work calendar.
A terrible thing to put in an instruction manual.
A bad excuse for eating someone else's leftovers.
The funniest thing to be caught doing on a doorbell camera.
A terrible new feature for a car.
The name of a very low-budget superhero.
A ridiculous reason to call a family meeting.
A sentence you never want to read in a restaurant menu.
""")
answer = answer_extra + [f.format(where=w) for w in picture_settings for f in answer_frames]

# Categories use recognizable answers and vary from factual to playful.
categories = lines("""
a country in North America
a country in South America
a country in Europe
a country in Asia
a country in Africa
a country in the Caribbean
a country that has a coastline
a country whose flag contains red
a country whose flag contains blue
a country whose flag contains green
a country that is an island
a world capital
a major city in the United States
a city in Canada
a city in Mexico
a city in Europe
a city in Asia
a state in the United States
a US state with a coastline
a US state that gets snow
a US national park
a famous mountain
a famous river
a famous lake
a famous island
a major ocean or sea
a famous bridge
a famous landmark
a king or queen in history
a famous historical leader
a famous inventor
a famous explorer
a famous scientist
a historical event
a president of the United States
a famous painting
a famous artist
a famous composer
a famous author
a famous poet
a fairy-tale character
a mythical creature
a character from a children's book
a classic board game
a card game
a playground game
a video game
a video game character
a sport played with a ball
a sport played without a ball
an Olympic sport
a Winter Olympic sport
a professional sports team
an NBA team
an NFL team
an MLB team
a famous athlete
a piece of sports equipment
a type of exercise
a dance style
a musical instrument
a genre of music
a famous singer
a famous band
a famous song
a movie starring a superhero
a movie with an animal in the title
a movie set in space
a comedy movie
an animated movie
a movie with a sequel
a TV sitcom
a reality TV show
a cartoon character
a fictional detective
a fictional villain
a fictional hero
a fictional place
a children's television show
a fast-food chain
a pizza topping
a sandwich filling
a pasta shape
a type of cheese
a dessert
a type of cake
a flavor of ice cream
a type of cookie
a breakfast food
a food from Latin America
a food from Italy
a food from Japan
a food from China
a food from India
a food from France
a food from the Middle East
a food from Mexico
a food from the Caribbean
a food from Southeast Asia
a food commonly served at a barbecue
a food that can be eaten with chopsticks
a food that is usually eaten with your hands
a food that comes in a can
a food that is usually frozen
a food people put on toast
a food that is commonly grilled
a red fruit
a green vegetable
a type of berry
a type of nut
a type of tea
a type of coffee drink
a soda brand
a cereal brand
a candy bar
a kitchen appliance
a cooking utensil
a kitchen ingredient
a spice
a type of bread
a salad ingredient
a soup
a sauce
a condiment
an animal found in the ocean
an animal found in a rainforest
an animal found in a desert
an animal found on a farm
an animal that lays eggs
an animal that can fly
an animal that has stripes
an animal that lives underground
an animal that hibernates
a breed of dog
a breed of cat
a type of bird
a freshwater fish
a saltwater fish
a type of insect
a type of reptile
a species of shark
a type of flower
a type of tree
a type of mushroom
a weather condition
a natural disaster
a planet or dwarf planet
a constellation
a gemstone
a metal
a color
a shade of blue
a type of fabric
a type of shoe
a type of hat
a piece of jewelry
a type of bag
a piece of winter clothing
a clothing brand
a car brand
a type of vehicle
a mode of public transportation
a type of boat
a car part
a road sign
a household appliance
a type of furniture
a cleaning product
a tool used for repairs
a type of light
a type of flooring
a room in a house
a gardening tool
a children's toy
a school subject
a school supply
a college major
a profession
a medical specialty
a type of doctor
a job involving animals
a job involving travel
a job involving food
a job involving music
a job involving sports
a place to volunteer
a hobby
a craft
a type of party
a holiday
a birthday gift
a wedding tradition
a vacation activity
a tourist souvenir
a reason to celebrate
a way to communicate
a type of social media platform
a smartphone app
a website
a computer accessory
a phone accessory
a type of camera
a type of store
a type of restaurant
a type of accommodation
a type of ticket
a measurement unit
a type of money
a language
a word for a happy emotion
a word for an angry emotion
a sound an animal makes
a type of dance music
a musical group with fewer than five members
a popular Halloween costume
a famous magician
a circus act
a kind of competition
a type of fabric pattern
a flower that people give as a gift
a thing people collect
a tool with a handle
a famous fictional pet
a popular amusement park ride
a famous fictional robot
a famous fantasy novel
a popular breakfast cereal
a type of noodle
a cooking technique
a type of seasoning
a breakfast pastry
a fruit with a pit
a fruit with seeds
a type of lettuce
a food with a crunchy texture
a food that melts
a food served on a stick
a word used in a restaurant
a famous fashion designer
a famous actor
a famous actress
a famous comedian
a beach activity
a winter activity
a summer camp activity
a way to relax
a common phobia
a board game piece
a feature of a smartphone
a household chore
a type of exercise equipment
a type of candy
a supermarket aisle
a type of juice
a famous castle
a building material
a public service
a mode of communication
a famous museum
a historical empire
a historical time period
a country known for spicy food
a country that has a royal family
a country where Spanish is spoken
a country where English is spoken
a country that borders the Mediterranean
a country that has hosted the Olympics
a city that has hosted the Olympics
a city known for its food
a product advertised on television
a traditional musical instrument
a famous musical
a famous ballet
a common pet
a type of aquarium fish
a type of tropical fruit
a type of bean
a type of grain
a type of potato dish
a type of chocolate
a famous fictional wizard
a famous science-fiction character
a famous comic strip
a comic book character
a popular children's snack
a toy that uses batteries
a famous amusement park
a fruit juice
a type of milk
a country known for skiing
a famous royal family
a famous chef
a type of dance performed with a partner
a popular outdoor game
a sport with a net
a sport with a racket
a sport that involves water
a sport that involves ice
a popular team mascot animal
a type of musical performance
a type of book
a type of magazine
a common type of hat
a type of watch
a type of shoe worn for sports
a type of personal care product
a beauty product
a kitchen tool that cuts things
a household item that uses batteries
a type of seating
a type of container
a material that can be recycled
a type of storm
a type of cloud
a type of ecosystem
a famous natural wonder
a famous waterfall
a type of rock
a type of shellfish
a type of seafood
a type of biscuit
a type of pastry
a traditional holiday food
a food with rice
a food with potatoes
a food with eggs
a food with noodles
a food with beans
a fruit that grows on trees
a vegetable that grows underground
a food that comes in a jar
a type of cooking oil
a type of jam
a kind of pancake
a kind of dumpling
a traditional breakfast drink
a fruit used in smoothies
a vegetable used in soup
a flower used in bouquets
a tree that loses its leaves
a tree that stays green year-round
a type of fence
a type of lock
a type of door
a type of window
a type of roof
a type of building
a room in a school
a room in a hotel
a room in a hospital
a room in a museum
a form of identification
a thing found on a map
a highway vehicle
a type of luggage
a type of aircraft
a type of bicycle
a part of a bicycle
a part of a computer
a part of a shoe
a part of the human body
a human sense
a body part with a joint
a piece of safety equipment
a type of emergency vehicle
a first aid supply
a term used in baseball
a term used in basketball
a term used in soccer
a term used in tennis
a term used in golf
a position in American football
a position in baseball
a position in soccer
a famous sporting event
a sound you might hear in a city
a sound you might hear in nature
a type of alarm
a reason to call a plumber
a reason to visit a vet
a place with a long line
a thing that gets lost easily
a thing people do before bed
a thing people do to wake up
a thing people do when they are bored
a reason people miss a flight
a reason someone might laugh
a reason someone might blush
a reason someone might run
a reason to put on sunscreen
a reason to wear gloves
a reason to open a window
a reason to carry an umbrella
a reason to use a flashlight
a reason to take a picture
a reason to turn off your phone
a reason to return a purchase
a reason to leave a party early
a reason to call a friend
a reason to write a thank-you note
a reason to buy flowers
a reason to bake a cake
a reason people wear costumes
a way to cool down on a hot day
a way to warm up on a cold day
a way to spend a rainy day
a way to save time in the morning
a way to make a room more comfortable
a way to make someone smile
a way to impress a guest
a way to decorate a birthday cake
a way to entertain a child
a way to pass time at an airport
a word you associate with a pirate
a word you associate with a circus
a word you associate with a beach
a word you associate with winter
a word you associate with a birthday
a word you associate with space
a word you associate with a zoo
a word you associate with a garden
a word you associate with a jungle
a word you associate with a castle
a word you associate with a wedding
a word you associate with summer camp
a word you associate with a haunted house
a word you associate with a carnival
a word you associate with a movie theater
""")
# Additional unrestricted questions: concrete characteristics in contexts with
# many plausible answers, with no requirement for technical trivia.
places=lines("""
in a kitchen
in a garage
in a classroom
in a living room
in a bedroom
in a bathroom
in a dining room
in an office
in a hotel room
in a restaurant
in a supermarket
in a department store
in a hardware store
in a clothing store
in a toy store
in a school
in a gym
in a library
in a museum
in a doctor's office
in a dentist's office
in an airport
in a train station
in an amusement park
in a movie theater
at a campsite
at the beach
at a picnic
at a wedding
at a birthday party
at a family reunion
at a barbecue
at a county fair
at a concert
at a sports game
at a coffee shop
at a farmer's market
at a bowling alley
at a community center
at a pet store
at a garden center
at a thrift store
at a shopping mall
at a school fair
at a convention
at a yard sale
at a flea market
at a bus station
at a hotel
at a vacation rental
at a park
at a pool
at a summer camp
at a ski lodge
at a stadium
at a food festival
at a holiday party
at a retirement party
at a housewarming party
at a neighborhood festival
at a college campus
at a bookshop
at an art supply store
at a gift shop
at a craft fair
""")
contexts=lines("""
Name something you might find {where}.
Name something you could accidentally forget {where}.
Name something you might hear {where}.
Name something you could photograph {where}.
Name something you might carry {where}.
Name something you might borrow {where}.
Name something you might need to clean {where}.
Name something that might break {where}.
Name something that could have a warning label {where}.
Name something made out of plastic you might find {where}.
Name something made out of metal you might find {where}.
Name something made out of wood you might find {where}.
Name something you might find on the floor {where}.
Name something you could find on a wall {where}.
Name something you might see someone holding {where}.
Name something you might see someone wearing {where}.
Name something you might see someone doing {where}.
Name something you might find in a bag {where}.
Name something you could use during an emergency {where}.
""")
# Restricted prompts are deliberately a minority. The categories are broad
# enough for common initials; never use more than two starting letters.
broad=lines("""
a first name
a last name
a city
a town
a country
a food
a fruit or vegetable
a vegetable
a dessert
a snack
a drink
a breakfast food
a restaurant
a brand
a store
a fictional character
a cartoon character
a movie
a television show
a song
a singer
a musical group
a musician
an actor
an actress
an athlete
a sports team
a famous person
a historical figure
an animal
a bird
a fish
a dog breed
a plant
a flower
a hobby
a sport or game
a school subject
a profession
a place
a household object
a kitchen item
a clothing item
a type of tool
a car model
a children's toy
a word describing an emotion
a word describing a person
a word that could appear on a menu
a word you might see on a sign
""")
# Five single-letter and five two-letter alternatives, all familiar initials.
letters=['A','B','C','M','S','B or C','P or S','M or T','A or R','D or F','G or H','L or N']
repeat=[f'Name {c}.' for c in categories]
repeat += [f.format(where=w) for w in places for f in contexts]
repeat += [f'Name {c} starting with {letter}.' if ' or ' not in letter else f'Name {c} starting with either {letter}.' for c in broad for letter in letters]
# Deduplicate and shuffle deterministically, so the file is easy to reproduce.
bank={'picture':list(dict.fromkeys(picture)),'answer':list(dict.fromkeys(answer)),'repeat':list(dict.fromkeys(repeat))}
for game,prompts in bank.items():
    assert len(prompts)>=2000,(game,len(prompts))
if __name__ == '__main__':
    for game,prompts in bank.items():
        print(game,len(prompts))
    path=Path(__file__).parent/'public'/'prompts.json'
    path.write_text(json.dumps(bank,ensure_ascii=False,separators=(',',':')),encoding='utf-8')
