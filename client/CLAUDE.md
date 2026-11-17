# Client

**Layering** (`client/src/`): `app/` holds routes only; `features/<domain>/<name>-view.tsx` holds UI; `features/<domain>/api.ts` has one typed function per endpoint (verb-named: `get*`, `submit*`, `review*`...) that throws `ApiError` on failure. Components never call `fetch`/`api` directly. Features may import another feature's `api.ts` but not its components; `features/curriculum/api.ts` is the shared owner of levels, courses, lessons and progress, and `features/curriculum/use-level.ts` (`useActiveLevel()`) is how every skill page picks its level; never hardcode one.

**Not yet on the API:** `src/app/admin` is a mockup on sample data. The server has no admin role yet, so the page returns 404 in production builds and only renders in development.
