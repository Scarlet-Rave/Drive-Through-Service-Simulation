# Drive-Through Service Simulation

**Drive-Through Service Simulation shows every car at a drive-through restaurant, compares two restaurants with the same customers, and finds how many kitchen staff are needed.**

### [Open the live website](https://drive-through-service-simulation.vercel.app/)

No installation or account is required.

The restaurant opens at the start of the lunch rush, with one person in the kitchen. Add kitchen staff and watch the line get shorter.

> Improved version, built in 2026. The original, an Undergraduate group project completed in April 2026, is no longer available.

## Screenshots

The restaurant and its customers are invented.

![The Watch page, with a long line of cars because the kitchen has one person](docs/screenshots/watch.png)

![The Compare page, with two restaurants serving the same customers](docs/screenshots/compare.png)

![The Best staffing page, recommending two kitchen staff and three at lunch](docs/screenshots/staffing.png)

## Main features

- Shows every car from arrival to pickup, and every cook at work
- Adds extra kitchen staff only for the lunch rush
- Compares two staffing plans over 200 simulated lunches
- Finds the plan with the fewest staff hours for a chosen visit time
- Lets you change how many cars arrive and how long each step takes

## How to use it

1. On **Watch**, change the kitchen staff and see how the line grows or shrinks.
2. Move the slider to any time from 11:00 am to 2:00 pm. Press **1×** for more speed.
3. On **Compare**, give restaurants A and B different staff and read the result below them.
4. On **Best staffing**, choose how long a visit may take. Select any plan to watch it.
5. Open **Settings** to change the number of cars and the times.

## How it works

Python runs the simulation in the backend. The pages send the chosen settings, and JavaScript draws the results.

Each car goes through ordering, payment and pickup in one lane. The kitchen starts the order after payment. Only a few cars fit between the windows, so a slow kitchen makes the line grow back to the entrance.

One lunch can be lucky or unlucky. That is why the Compare page uses 200 lunches and Best staffing uses 100, with the same customers for every plan.

| Kitchen staff | Average visit | Staff hours |
| --- | --- | --- |
| 1 all day | 63.3 minutes | 3 |
| 2 all day | 11.7 minutes | 6 |
| 2, and 3 at lunch | 7.7 minutes | 7 |
| 3 all day | 7.1 minutes | 9 |

These results use the starting settings, which are assumptions.

## What is new in this version

The original was a model in Arena, a simulation program. It compared one and three kitchen staff.

| Original result | 1 kitchen staff | 3 kitchen staff |
| --- | --- | --- |
| Kitchen busy | About 98% | About 75% |
| Customer waiting time | About 35 to 45 minutes | 5 to 9 minutes |

The new results are different, because the original did not record its arrival and service times.

- **Added:** A moving view of the restaurant, a comparison over many lunches, a search for the best staffing and your own settings.
- **Corrected:** Extra staff for busy hours is now really tested. The original results only compared one and three staff all day.
- **Kept:** The steps from arrival to pickup, and the kitchen as the main cause of waiting.
- **Removed:** The need for special software.

## Important notes

- The number of cars and all times are assumptions, not measurements from a real restaurant.
- Nobody leaves the line early, and each cook makes one order at a time.
- Average visits include the cars that leave after 2:00 pm.
- Your settings are saved only in your browser. The backend does not store anything.

## Project structure

| To change | Go to |
| --- | --- |
| Starting settings and limits | `drive_through/setup.py` |
| How cars, windows and cooks behave | `drive_through/simulation.py` |
| Averages, comparison and staffing plans | `drive_through/analysis.py` |
| Addresses of the backend | `main.py` |
| Pages | `public/js/app.js` |
| Restaurant drawings | `public/js/map.js` and `public/js/street.js` |
| Colours and layout | `public/css/app.css` |
| Tests | `tests/` |

## Run the project locally

**Requirements:** Python 3.10 or newer.

```bash
git clone https://github.com/Scarlet-Rave/Drive-Through-Service-Simulation.git
cd Drive-Through-Service-Simulation
pip install -r requirements-dev.txt
uvicorn main:app --port 4810
```

Then open http://localhost:4810 in your browser. The backend is described at http://localhost:4810/api/docs.

Run `python -m unittest` to test the simulation and the backend, and `python tests/browser.py` to test the pages. The second one requires Google Chrome.

**Built with:** Python and FastAPI for the backend. HTML, CSS and JavaScript for the pages. Playwright is used for testing.

**Credits and usage:** The [Onest](public/fonts/Onest-OFL.txt) font is used under the SIL Open Font License. This project does not have an open-source license yet.
