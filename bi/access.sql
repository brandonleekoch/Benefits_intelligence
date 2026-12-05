-- Run as publication owner with psql -v reader_role=YOUR_EXISTING_ROLE.
GRANT USAGE ON SCHEMA bi TO :"reader_role";
GRANT SELECT ON bi.publications, bi.sections TO :"reader_role";
