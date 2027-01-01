# Sports clubs discovery preview

The redesigned `/clubs` page uses the existing community clubs API for real clubs, creation, editing and membership. When the API returns no clubs on a local `localhost` or `127.0.0.1` preview, six explicitly labelled sample cards fill the discovery grid. They are frontend-only fixtures, are never written to SQLite, and their detail panel cannot join or manage a club. On non-local hosts, an empty database shows the normal empty state.

Sport and name filters work on the displayed cards. The Create Club form writes real data using the existing API; once a real club exists, the sample cards disappear. The page keeps the current sidebar and route structure.

Real club details are read from `/api/community/clubs/{id}` and show the organiser's member code, joined status, member count, and member codes. The current data model does not associate sessions with clubs, so the details panel states that club-linked activities are unavailable. Creation rejects another club with the same name and sport, ignoring name case. Join and leave continue through the existing membership API and refresh the detail view.
