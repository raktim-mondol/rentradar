# App Flow Document for RentRadar

## Onboarding and Sign-In/Sign-Up
A new user first lands on the RentRadar landing page by visiting the website URL or clicking a promotional link. The landing page displays a clear headline, an overview of features, and a prominent Get Started button. When the user clicks Get Started, they are taken to the sign-up page. On this page, the user can register with their email and choose a password or use one of the social login options such as signing in with Google or Apple. After entering their details, the user submits the form and receives a confirmation email to verify their account. Clicking the verification link brings them back to RentRadar, where they are prompted to select a role—such as renter, landlord, investor, or agency—and choose a subscription plan or start with the free tier. The billing information is collected via Stripe Checkout if the user picks a paid plan. Once payment is successful or the plan is confirmed, the user is directed to the main dashboard. For returning users, the Sign In link on the landing page brings them to a login form where they enter their email and password or choose a social login method. If the credentials are invalid, an error message appears with an option to reset the password. Clicking Forgot Password sends a reset link to the user’s email. The link leads to a page where the user can enter a new password. After resetting, they return to the login page. To sign out, the user clicks the profile icon in the header and chooses Sign Out, which ends their session and returns them to the landing page.

## Main Dashboard or Home Page
After signing in, the user arrives at the RentRadar dashboard. The screen is divided into a header across the top, a left-hand side navigation panel, and a main content area. The header shows the RentRadar logo on the left and the user’s name or avatar on the right, which opens a menu for profile, billing, and sign-out options. The navigation panel lists links to the main modules: Saved Suburbs, Map View, Alerts, Landlord Appraisal, Investor Yield Tracker, API Integration, and Settings. In the main content area, the user sees an overview of their saved suburbs with snapshot cards showing the latest rent forecast, affordability score, and vacancy rate. Below that there is a quick summary of any active alerts and recent activity. A search bar sits at the top of the main area, inviting the user to type in a suburb name. Clicking on one of the sidebar links or a saved suburb card changes the main content area to the corresponding page.

## Detailed Feature Flows and Page Transitions
When the user types a suburb name into the search bar and selects a suggestion, they are taken to the Suburb Detail page. This page shows a forecast chart for the next three to six months, a colored gauge representing the affordability score, and an interactive heatmap of vacancy rates. Underneath, demographic insights are displayed along with a button labeled Set Alert. Clicking Set Alert opens a modal where the user enters a target rent range or budget threshold and chooses to receive notifications in-app, by email, as mobile push, or via SMS. After saving the alert, the user returns to the Suburb Detail page where a confirmation banner appears.

From the Suburb Detail page, a landlord can switch to the Appraisal tab. Here the user fills in property details such as number of bedrooms, bathrooms, and property type. Hitting Calculate displays low, median, and high rent estimates along with a list of comparable market listings and a button to export the results as a branded PDF or download a raw CSV file. Investors use the Yield Tracker link in the sidebar to open a dedicated page with charts showing rental yield percentages, average days on market, and capital growth for each watched suburb. They can add or remove suburbs from their watchlist and view hotspot rankings based on yield metrics.

Clicking Map View in the sidebar expands to a full-screen map powered by Mapbox. The map overlays suburb polygons colored by vacancy rate, and filters at the top allow switching between vacancy, forecasted rent change, or affordability layers. Users can click any suburb on the map to open a mini-detail drawer with key metrics and a link that takes them to the full Suburb Detail page.

The Alerts screen shows a list of all alerts the user has created, with columns for suburb name, trigger condition, notification channels, and status. Each alert row has an Edit link that opens the same modal used on the Suburb Detail page. There is also a history tab where past alert events are listed chronologically. Agency users have an API Integration page, where they can view or regenerate their API keys, read usage stats in a chart, and see webhook setup instructions for automated data pushes. Clicking the documentation link opens the full Swagger UI documentation in a new tab.

Mobile users follow the same flow inside the React Native app. When they enable push notifications in the Settings tab, the app shows a native permission prompt. After granting permission, alert triggers send instant push messages to their device, which deep link back into the appropriate page in the app.

Administrators sign in through the same workflow but are redirected to an internal admin panel. This panel shows user management, subscription oversight, API key approvals, data pipeline health, and content moderation queues. Admins can search for users, view their roles and subscription status, adjust billing in Stripe, and deactivate accounts if needed.

## Settings and Account Management
Users access Settings from the header menu or the sidebar. On the Profile tab, they can update personal details such as name, email address, and phone number. The Password tab allows changing the current password by entering the existing password and the new one. The Notifications tab lists channels for in-app alerts, email frequency options for weekly or monthly digests, push notification toggle, and SMS enablement. Users can update their alert schedule preferences for report exports. The Billing tab shows the active subscription plan, next payment date, and a link to the Stripe Customer Portal where they can manage payment methods, change plans, or cancel subscriptions. Agency users see an API Keys tab under Settings with options to generate new keys, copy them securely, and view rate limit usage charts. After any change, a confirmation message appears and the user can click Return to Dashboard to get back to the main flow.

## Error States and Alternate Paths
If a user enters an incorrect password or email at login, an inline error message appears explaining the issue and directs them to try again or click Forgot Password. On the Forgot Password page, if an unregistered email is entered, the user sees a message that no account exists and is prompted to sign up. When network connectivity is lost on any page, a banner appears stating Connection Lost and the app attempts to reconnect automatically. If reconnection fails after several attempts, a Retry button appears. During subscription payment failures, a notification explains the card could not be charged and invites the user to update payment details. Trying to access a paid feature on the free plan triggers a modal that describes the feature, shows price, and offers to upgrade now. If the user dismisses the modal, they return to the previous page. For server errors such as a missing suburb record or API outage, a friendly error page displays a message like Something Went Wrong along with a button to return to the Dashboard.

## Conclusion and Overall App Journey
From the moment a new user lands on RentRadar’s homepage and signs up, they move seamlessly into a personalized dashboard where they can search suburbs, view forecasts, and manage notifications. Renters can explore affordable areas and receive alerts when prices fit their budget. Landlords gain instant appraisal estimates and exportable market reports. Property investors track yield and receive hotspot alerts. Agency clients manage API keys and data feeds. Throughout the app, error messages guide users back on track and settings pages let them control every aspect of their account and notifications. This journey ensures every user role experiences a clear path from sign-up through daily use and advanced workflows, delivering RentRadar’s promise of intelligent rental forecasting.

ASCII Flowchart
```
[Landing Page]
      |
      v
[Sign Up / Sign In] -> [Email Verification]
      |
      v
[Choose Role & Plan] -> [Stripe Checkout if Paid]
      |
      v
   [Dashboard]
      |        |         |         |
      v        v         v         v
[Suburb Detail] [Map View] [Alerts] [Landlord Appraisal]
      |                 |         |
      v                 v         v
[Set Alert]       [Configure Filters] [Calculate Rent]
      |                 |         |
      v                 v         v
[Notification]   [View Map Bubble] [Export Report]
      |
      v
[In-App / Email / Push / SMS]
```