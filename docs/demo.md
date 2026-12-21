# Walk through an incident

[Back to Syntaxis](../README.md)

Start the demo, use fictional information and sign out between roles. The arrow next to the name at the bottom of the sidebar returns you to the role chooser. On mobile, open the menu first.

![Syntaxis local demonstration accounts](login.png)

## 1. Report as a client

Choose **Client** and select **Report incident**. Enter “Unrecognized device notification”, choose **Account access** and **High**, then specify “Demo identity portal” as the affected asset. Describe when the alert appeared and whether access still works. Submit and note the incident ID. Attach a harmless text file containing a fictional timestamp. Confirm that the name, size and SHA-256 digest appear.

## 2. Assign as the administrator

Choose **Administrator**. Press / to focus the search field, enter the incident ID and open the result. Select **Zara Malik** and assign the incident. The case moves from New to In triage. Team now includes it in Zara’s workload.

## 3. Investigate as the analyst

Choose **Security analyst**. Open the assigned case and select **Start investigation**. Add “Confirm enrollment timestamp” as a staff-only note. Post a separate client update asking whether a device was recently enrolled. Propose a 75-credit estimate for reviewing enrollment history. Use “Confirmed an approved test device with the owner” as a fictional resolution.

## 4. Review as the client

Return to **Client**. Confirm that the shared update is visible and that the staff note is absent. Accept or decline the estimate. Download the JSON record or use **Print report** to save a PDF in the browser.

If an issue remains, explain why and reopen the case. It returns to triage for the same analyst. Otherwise, accept and close. Closure is final and withdraws any pending estimate. Credits have no cash value.

## 5. Check the results

Review Activity and the overview chart. Select a severity or metric to filter the queue. The dashboard shows the current scope for the signed-in user. The 7, 14 and 30 day windows use UTC. New reports and resolutions use their actual timestamps. The sample history is generated once and persists across restarts.
