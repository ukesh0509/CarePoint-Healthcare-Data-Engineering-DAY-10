# Final Member 3 handoff

Use the central MySQL database CarePoint_Healthcare_DB (not CarePoint_Member3_Stage or CarePoint_Member3_Warehouse_Demo). Its 11 business tables and patient cross-reference match Member 2's original DDL. Use Patient.canonical_patient_key for distinct people; Patient.patient_id identifies unique cleaned source registrations. Null visit appointment IDs are permitted. Patient_Cross_Reference contains 68 unresolved mapping rows for audit and must not become patient entities. Doctor contains 60 derived identifiers with primary department selected by appointment frequency, breaking ties by department ID.

The central full load and replay were verified: 50,832 source records plus 60 doctors, 50,892 final rows. All 10 source datasets were integrated. The incremental lab and bill correction, duplicate payments and actual CHECK rollback were tested in an isolated same-schema demo. These corrections must not enter central baseline reporting unless independently approved and published through the appropriate integration process.

Member 4 should query the central warehouse and compute bill/payment and dispensing reconciliation independently. Member 5 should implement and verify the trusted-management publication gate, use ETL_Run_Control for run status/freshness, and test failure evidence from the isolated database. Do not calculate patient counts using rows alone or treat successful payments as certified net revenue.

Run order: Member 1 shared cleaned data -> Member 2 SQL schema -> Member 3 warehouse_etl.py -> Member 4 analytics -> Member 5 quality gate/final integration.

Reproduction: see README and warehouse_integration.md. No secrets or real patient data are included. Original team source and SQL files are preserved. Final team end-to-end validation remains separate from this verified ETL component.
