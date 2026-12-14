# Session discovery regression checks (PB04)

Open Discover sessions with a test account. Use existing published sessions. These checks do not require bookings or changes to session data.

In the browser Network panel, filter for `sports/activities` and clear the log after the initial load. All times below are Malaysia time (UTC+08:00). Choose a future date D.

## Filter boundaries

| Input | Expected result |
| --- | --- |
| Set both date-time fields to D at 18:00, then move the upper bound to 17:59 | Both cases show a range warning. Apply filters stays disabled. Pressing Enter sends no request. |
| Start at D 23:30 and end at 00:30 the next day | Warning clears. Apply sends both dates with the +08:00 offset. |
| Clear the upper bound and apply | Only the lower date-time bound is sent. |
| Reset, then set Time from to 18:00 and Time until to 18:00 or 17:59 | Apply is disabled. The previous results remain visible. |
| Change Time until to 19:00 and apply | Warning clears. The request contains time_from=18:00 and time_until=19:00. |
| Reset while a range is invalid | The warning disappears, fields clear and the unfiltered request starts at offset zero. |

## Results and keyboard access

- Search for a unique string that matches no title or venue. Verify the empty message appears after loading and is exposed as a status. Reset to recover.
- With a screen reader, navigate between View details buttons. Each name should include the session title and start time in MYT. Press Enter and confirm focus moves to the matching details heading.
- With multiple pages available, activate Load more. Earlier cards should remain, the offset should equal the previous card count and the updated status should report the total shown. On the last page the Load more button should disappear.
- Apply a different sport after loading more. Check that the offset returns to zero and the new results replace the previous cards.

For a failure, record the browser, viewport, input values and expected versus observed behavior. Omit cookies, tokens and participant information.
