# Run and deploy AgriFlow

| Part | What it gives you |
|---|---|
| 1 | Everything running on your computer with one double-click (Docker) |
| 2 | Your code on GitHub |
| 3 to 5 | Public demo links on Render |

Parts 2 to 5 do not need Docker on your computer. Render builds the app on its own servers.

---

## Part 1. One-click start on your computer

**Install Docker Desktop (once)**

1. Open PowerShell and run `winget install --id Docker.DockerDesktop -e`.
2. Restart the computer.
3. Open Docker Desktop, accept its terms and wait until it says the engine is running. If it asks you to install or update WSL, follow its instructions.

**Start AgriFlow**

1. Open the project folder and double-click `start-docker.bat`.
2. If Windows says it protected your PC, choose **More info**, then **Run anyway**. Do this only for files you got from this project.
3. Wait. The first run takes several minutes.

| App | Address | Demo sign-in |
|---|---|---|
| Farmer App | http://localhost:8081 | Choose **Ramlal Patidar**, request the OTP, enter `123456` |
| Manager App | http://localhost:8082 | **Manager: can approve** |
| API check | http://localhost:8080/api/health | none |

- **Stop:** double-click `stop-docker.bat`.
- **Reset demo data:** use **Reset demo** in the Manager App, or run `docker compose down -v`.
- **Change ports:** copy `.env.example` to `.env` and edit it.
- Mac or Linux: run `docker compose up -d --build` in the project folder.

---

## Part 2. Put the code on GitHub

Save `upload-agriflow.ps1` in Downloads. Extract `agriflow-deploy-ready.zip` in Downloads. Then run in PowerShell, as one line:

```powershell
powershell -ExecutionPolicy Bypass -File "C:\Users\ABC\Downloads\upload-agriflow.ps1" -Source "C:\Users\ABC\Downloads\agriflow-deploy-ready" -FreshHistory
```

If it says the repository **already exists and has files**, run this instead. It adds and updates files and deletes nothing on GitHub:

```powershell
powershell -ExecutionPolicy Bypass -File "C:\Users\ABC\Downloads\upload-agriflow.ps1" -Source "C:\Users\ABC\Downloads\agriflow-deploy-ready" -Update
```

Authorize only in your own browser on github.com, signed in as `aryanojha12`. Type `YES` after checking the summary.

---

## Part 3. Connect GitHub to Render

1. Open https://dashboard.render.com and sign in.
2. Choose **New**, then **Blueprint**.
3. If asked, connect GitHub. On the GitHub page:
   - check that the account is `aryanojha12`
   - choose **Only select repositories** and pick `agriflow-voice`
   - confirm the install
4. If Render asks for card details, stop. This setup uses only free plans.

---

## Part 4. Deploy

1. Select the `agriflow-voice` repository, branch `main`. Render reads `render.yaml` and lists three services.
2. Fill in the values it asks for:

| Service | Name of value | What to type |
|---|---|---|
| agriflow-voice-api | `CORS_ORIGINS` | `https://agriflow-voice-farmer.onrender.com,https://agriflow-voice-manager.onrender.com` |
| agriflow-voice-farmer | `VITE_API_URL` | `https://agriflow-voice-api.onrender.com` |
| agriflow-voice-manager | `VITE_API_URL` | `https://agriflow-voice-api.onrender.com` |

3. Confirm the deployment and wait until all three show as deployed. The first build takes several minutes.

---

## Part 5. Check the addresses (important)

Render may add extra characters to an address if the name is taken. Open each service and compare the address shown at the top of its page with the table above.

If any address differs:

1. In **agriflow-voice-api**, open **Environment** and set `CORS_ORIGINS` to the two real web app addresses, separated by a comma, with no spaces. Save and deploy.
2. In **both** web apps, open **Environment** and set `VITE_API_URL` to the real API address. Choose the save option that **rebuilds** the site. The address is fixed into the app when it is built.

**Test, in this order**

1. Open `<API address>/api/health`. Wait until it shows `"status":"ok"`.
2. Open the Farmer App, sign in as Ramlal Patidar (OTP `123456`) and submit produce.
3. Open the Manager App, sign in as **Manager: can approve** and find that collection.
4. In Chrome or Edge, allow the microphone and try one voice command in each app.

---

## If something goes wrong

| What you see | Likely cause and fix |
|---|---|
| "Failed to fetch" in an app | The API is waking up (wait a minute and retry), or `CORS_ORIGINS` or `VITE_API_URL` is wrong (Part 5) |
| "Request failed (404)" at sign-in | `VITE_API_URL` is missing or wrong. Fix it and rebuild the web app |
| A deploy failed | Open the service, then **Logs**, and copy the last error lines |
| Docker: "port is already allocated" | Another program uses the port. Change it in `.env` |
| Microphone does not work | Use Chrome or Edge on `https://` or `localhost`, and allow the microphone. Typing always works |

---

## Before you share the links

- **It is an open demo.** Anyone with a link can sign in as any demo account, including the manager, and can reset the data. Use made-up data only. Never enter real farmer or bank details.
- **Free plan sleep.** The API sleeps after 15 minutes without visitors and takes about a minute to wake. Open the health address a few minutes before presenting.
- **Data is temporary.** On Render's free plan, records you add are lost when the API sleeps, restarts or redeploys. The starting demo data comes back.
- **Monthly limit.** Render gives 750 free hours per workspace each month.
- **Keep AI keys out of the public demo.** The apps work without `ANTHROPIC_API_KEY`. If you add one, strangers could use up your credit.
- **Known issue.** A voice command to approve a farmer's urea order can prepare a payment approval instead. Read the confirmation card before confirming, or approve input orders with the buttons.
