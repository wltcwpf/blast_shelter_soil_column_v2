# Hollow Soil Column — Streamlit

Interactive incremental elastic simulation of an annular soil specimen with a stiff outer hoop membrane, softer inner hoop membrane, and pressurized air cavity.

## Upload and deploy without using Git commands

1. Extract `soil-column-streamlit.zip` on your computer.
2. Create a new GitHub repository, for example `soil-column-streamlit`.
3. In the repository, select **Add file → Upload files** (a new empty repository also shows an upload-existing-file link).
4. Upload the **contents** of the extracted project folder, not the ZIP itself. `streamlit_app.py`, `model.py`, and `requirements.txt` must appear at the repository root. Upload README.md, MODEL.md, tests/, and example_parameters.json too. Hidden `.streamlit/`, `.github/`, and `.gitignore` are optional for deployment; if your file chooser hides them, the app still runs without them.
5. Commit the files.
6. Open https://share.streamlit.io/ and connect your GitHub account.
7. Create a new app, choose the repository and branch (usually `main`), and set the entrypoint to **streamlit_app.py**.
8. In advanced settings, select **Python 3.12**, then deploy. No secrets, API keys, datasets, or external system packages are required.

If you uploaded the project as a nested folder, either move its contents to the root or select `soil-column-streamlit/streamlit_app.py` as the entrypoint. Keep model.py and requirements.txt alongside it.

Official deployment guide: https://docs.streamlit.io/deploy/streamlit-community-cloud/deploy-your-app/deploy
Dependency placement: https://docs.streamlit.io/deploy/streamlit-community-cloud/deploy-your-app/file-organization

## Run locally

Use Python 3.12 (recommended). In a terminal inside the project directory:

```bash
python -m venv .venv
```

Activate the environment on Windows PowerShell:

```powershell
.venv\Scripts\Activate.ps1
```

Or on macOS/Linux:

```bash
source .venv/bin/activate
```

Then:

```bash
python -m pip install -r requirements.txt
python -m streamlit run streamlit_app.py
```

## Features

- Inputs in mm, MPa, kPa, and N; internal calculations in SI units.
- Live specimen cross section with undeformed outlines and adjustable displacement exaggeration.
- Radial displacement profile through the soil annulus.
- Load–shortening, radial displacement, and cavity-pressure curves.
- Comparison of sealed isothermal air with regulated constant pressure.
- CSV sweep and parameter JSON downloads.
- Input validation and small-deformation screening messages.
- GitHub Actions workflow for mechanics and app checks.

The loading slider is a quasi-static load progression, not a time-dependent simulation. The parameter JSON is an export for reproducibility, not an in-app import. Illustrative defaults are supplied in example_parameters.json.

## Validate

```bash
python -m unittest discover -s tests -v
```

Tests check the analytical free-uniaxial elastic limit, energy stiffness symmetry and positivity, equilibrium, gas coupling, radial boundaries, linearity, invalid input, and Streamlit startup/control interaction.

## Model scope

This is a small-strain incremental model about an already pressurized equilibrium. It assumes a shared rigid top plate spanning both soil and air, frictionless radial movement at the plates, maintained membrane contact, and hoop-only membrane stiffness. It omits initial inflation, prestress geometric stiffness, soil yielding, drainage, buckling, wrinkling, and heightwise bulging. Read MODEL.md before interpreting results. Parameters and results are illustrative until calibrated.

For loading applied to the annular soil alone with a mechanically independent cavity end cap, revise the boundary conditions rather than using this shared-plate model unchanged.

## Project files

- streamlit_app.py: user interface and visualization
- model_guide.py: ten-step in-app model and assumptions walkthrough with live numerical examples
- model.py: mechanics, parameter validation, and load sweep
- MODEL.md: derivation and interpretation
- requirements.txt: dependencies
- example_parameters.json: SI-unit defaults
- tests/: numerical and app tests
- .streamlit/config.toml: optional theme
- .github/workflows/tests.yml: optional automated checks

## Updating an existing deployment

Replace streamlit_app.py and add model_guide.py in the same repository directory. The mechanics and dependency files are unchanged. Commit both files together. The new third tab is **Step-by-step model guide**, with ten expandable explanations and examples that respond to the sidebar inputs.

## Revised defaults

Height 600 mm; outer radius 300 mm; inner radius 100 mm; soil modulus 10 MPa; Poisson ratio 0.30; inner membrane modulus 1 MPa and thickness 0.5 mm; outer membrane modulus 75,000 MPa and thickness 0.5 mm; sealed isothermal air; initial gauge pressure 50 kPa; atmospheric pressure 101.33 kPa; maximum force 10,000 N; applied load 100%; displacement exaggeration 10×.

For this update replace streamlit_app.py, model_guide.py, and model.py together; the complete package also updates example_parameters.json and tests.

## New page: Soil–bag tests

Use the sidebar navigation to open **Soil Bag Tests**. This additional page simulates a rectangular sand specimen in a bag, with no central air cavity. Every numerical input is an editable numeric text box. Choose Paper or Membrane to load illustrative editable bag presets. Soil behavior is an empirical hyperbolic loading curve followed by exponential softening; confinement is approximated from prescribed lateral expansion and bag tension. Optional tensile damage represents loss of bag resistance. These equations are not a calibrated elastoplastic soil model.

The five supplied test records are included as full-resolution `data/test_1.csv` through `data/test_5.csv`. The manifest records original names and row counts. Values preserve the original position in inches and load in lbf. They are converted for comparison at runtime. Publishing the app/repository also publishes these supplied data. No external downloads or additional Python packages are required.

The KEVIDKO Solex kraft bag is nominally 254 × 254 × 254 mm. Four adjacent 50.8 mm Gorilla duct tape rings cover 80% of its height. Tape stiffness defaults to zero pending measurement. The model adds height-averaged tape pressure (ring count × width / height) × tensile stiffness per unit width × lateral strain / equivalent radius. Tape stays elastic and intact. Paper properties are illustrative. Tests 1–3 are standard cubes under displacement control, 4 uses dried sand under displacement control, and 5 uses load control. Per-test editable dimensions, contact offsets, load tares, and machine compliance allow explicit correction. Stress–strain comparison requires confirmation of actual dimensions. RMSE uses equal-weight occupied displacement bins within the common range; it is descriptive agreement, not independent validation. Changing sidebar geometry does not overwrite per-test edits.

### Upgrade your existing deployment

Keep `streamlit_app.py` as the entrypoint. Upload the entire extracted project contents, preserving folders. In particular add `bag_model.py`, `pages/2_Soil_Bag_Tests.py`, and the complete `data/` folder. Streamlit automatically shows the new page in sidebar navigation. Existing hollow-column code and its defaults are retained. Run `python -m unittest discover -s tests -v` locally to check both pages.

Project/repository name: soil-column-streamlit_v2. Keep streamlit_app.py as the Streamlit entrypoint.

The soil–bag Model explanation tab now includes annotated interactive plots of the soil peak, residual resistance, stiffness scale, softening strain scale, loading-scale sensitivity, and lateral expansion ratio. These illustrations update with the sidebar parameters. Upload soil_bag_guide.py and the revised pages/2_Soil_Bag_Tests.py together.

### Soil calibration

Select T1–T5 to load independent effective fits. Reload restores soil parameters only. Original illustrative model restores the old loading law. Fit keys: E (MPa), cap (kPa), ep, soft and res (%), seat (mm), n (dimensionless). Run python fit_bags.py with SciPy installed to regenerate data/fits.json offline. SciPy is not needed for deployment. Each fit uses nonnegative observations, 200 equal travel bins, and a peak residual multiplied by four; reported calibration RMSE excludes the extra peak term. Live overlap metrics use 100 simulation bins. Do not extrapolate residual strength from the short tails. Tape effects may already be absorbed in fitted soil parameters.

T4 starts at 0% gravimetric water content. T1–T3 and T5 are unknown. Enter measured values, choose an in-range target and apply to linearly interpolate each parameter between neighboring displacement-controlled anchors. This is a sensitivity scenario, not an identified moisture law. Reapply after edits. Settings export records inputs and the applied source.
