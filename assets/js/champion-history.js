// Every undisputed UFC title holder by division, so each fighter of the catalogue who held a belt is
// shown as a former champion. Reviewed list (UFC records, «List of UFC champions»), with the champions of the official rankings up to December 2026. Who holds
// each belt now still comes from the official rankings (synchronizeChampionships in fighter-championships.js), which
// mark a belt «current» and the previous holder's «former»: this list only adds the belts the catalogue lacked.
// Interim titles are left out, as the profiles say («No incluye cinturones interinos»). To add a new champion,
// append the name to its division.
export const championHistory = {
  'Peso pesado': {
    undisputed: ['Mark Coleman', 'Maurice Smith', 'Randy Couture', 'Bas Rutten', 'Kevin Randleman', 'Josh Barnett', 'Ricco Rodriguez',
      'Tim Sylvia', 'Frank Mir', 'Andrei Arlovski', 'Brock Lesnar', 'Cain Velasquez', 'Junior dos Santos', 'Fabrício Werdum',
      'Stipe Miocic', 'Daniel Cormier', 'Francis Ngannou', 'Jon Jones', 'Tom Aspinall', 'Ciryl Gane'],
  },
  'Peso semipesado': {
    undisputed: ['Frank Shamrock', 'Tito Ortiz', 'Randy Couture', 'Vitor Belfort', 'Chuck Liddell', 'Quinton Jackson', 'Forrest Griffin',
      'Rashad Evans', 'Lyoto Machida', 'Mauricio Rua', 'Jon Jones', 'Daniel Cormier', 'Jan Błachowicz', 'Glover Teixeira',
      'Jiří Procházka', 'Jamahal Hill', 'Alex Pereira', 'Magomed Ankalaev', 'Carlos Ulberg'],
  },
  'Peso medio': {
    undisputed: ['Dave Menne', 'Murilo Bustamante', 'Evan Tanner', 'Rich Franklin', 'Anderson Silva', 'Chris Weidman', 'Luke Rockhold',
      'Michael Bisping', 'Georges St-Pierre', 'Robert Whittaker', 'Israel Adesanya', 'Alex Pereira', 'Sean Strickland',
      'Dricus du Plessis', 'Khamzat Chimaev'],
  },
  'Peso wélter': {
    undisputed: ['Pat Miletich', 'Carlos Newton', 'Matt Hughes', 'B.J. Penn', 'Georges St-Pierre', 'Matt Serra', 'Johny Hendricks',
      'Robbie Lawler', 'Tyron Woodley', 'Kamaru Usman', 'Leon Edwards', 'Belal Muhammad', 'Jack Della Maddalena', 'Islam Makhachev'],
  },
  'Peso ligero': {
    undisputed: ['Jens Pulver', 'B.J. Penn', 'Sean Sherk', 'Frankie Edgar', 'Benson Henderson', 'Anthony Pettis', 'Rafael dos Anjos',
      'Eddie Alvarez', 'Conor McGregor', 'Khabib Nurmagomedov', 'Charles Oliveira', 'Islam Makhachev', 'Ilia Topuria',
      'Justin Gaethje'],
  },
  'Peso pluma': {
    undisputed: ['José Aldo', 'Conor McGregor', 'Max Holloway', 'Alexander Volkanovski', 'Ilia Topuria'],
  },
  'Peso gallo': {
    undisputed: ['Dominick Cruz', 'Renan Barão', 'T.J. Dillashaw', 'Cody Garbrandt', 'Henry Cejudo', 'Petr Yan', 'Aljamain Sterling',
      "Sean O'Malley", 'Merab Dvalishvili'],
  },
  'Peso mosca': {
    undisputed: ['Demetrious Johnson', 'Henry Cejudo', 'Deiveson Figueiredo', 'Brandon Moreno', 'Alexandre Pantoja', 'Joshua Van'],
  },
  'Peso pluma femenino': {
    undisputed: ['Germaine de Randamie', 'Cris Cyborg', 'Amanda Nunes'],
  },
  'Peso gallo femenino': {
    undisputed: ['Ronda Rousey', 'Holly Holm', 'Miesha Tate', 'Amanda Nunes', 'Julianna Peña', 'Raquel Pennington', 'Kayla Harrison'],
  },
  'Peso mosca femenino': {
    undisputed: ['Nicco Montaño', 'Valentina Shevchenko', 'Alexa Grasso', 'Natalia Silva'],
  },
  'Peso paja femenino': {
    undisputed: ['Carla Esparza', 'Joanna Jędrzejczyk', 'Rose Namajunas', 'Jéssica Andrade', 'Zhang Weili', 'Mackenzie Dern'],
  },
};

// Adds to each catalogue fighter (found with the site's own name lookup) the belts of this list it lacks, as «former».
// Returns the names that matched no fighter (most are not in the catalogue) and the belts added, for the tests.
export function applyChampionHistory(findFighter) {
  const added = [], unmatched = [];
  for (const [division, kinds] of Object.entries(championHistory)) {
    for (const [type, names] of Object.entries(kinds)) {
      for (const name of names) {
        const fighter = findFighter(name);
        if (!fighter) { unmatched.push(name); continue; }
        const belts = fighter.championships ||= [];
        if (belts.some(b => b.name === division && (b.type || 'undisputed') === type)) continue;
        belts.push({name: division, status: 'former', type, source: 'https://www.ufc.com/rankings'});
        added.push(`${fighter.id}: ${division}`);
      }
    }
  }
  return {added, unmatched};
}
