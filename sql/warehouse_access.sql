-- Run as the warehouse owner with psql -v reader_role=existing_analyst_role.
GRANT USAGE ON SCHEMA warehouse, history TO :"reader_role";
GRANT SELECT ON ALL TABLES IN SCHEMA warehouse, history TO :"reader_role";
ALTER DEFAULT PRIVILEGES IN SCHEMA warehouse, history
    GRANT SELECT ON TABLES TO :"reader_role";
