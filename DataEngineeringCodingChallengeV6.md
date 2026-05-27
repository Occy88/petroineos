Petroineos Data Engineering Challenge

The data analysis team requires a new data pipeline for downloading and cleaning energy trend data.
The data, which is available on the UK government's website, contains information about the supply and
use of various energy sources. Your job is to develop a script that can load and clean this data, validate
its quality, and save it as a CSV file. The script should be scheduled to run daily to check for any new
files, ensuring that the latest data is always available to the analyst.

The analyst wants you to start with the dataset "Supply and use of crude oil, natural gas liquids, and
feedstocks" from the UK government's website: https://www.gov.uk/government/statistics/oil-and-oil-
products-section-3-energy-trends. The data comes as an Excel spreadsheet with multiple tabs, where
the analyst is only interested in the “Quarter” tab. Attached to the coding challenge as
‘PetroineosCodingChallengeInputData.xlsx’, but feel free to get the latest version from the website
directly.

Your tasks

Part A - Table design and schema
Create a file called table.md and outline how you would structure a delta or iceberg table for optimal
read and write performance. Please describe your assumptions about the usage of the data.
Consider the following aspects

        a. Table usage from a business perspective
                i. Describe the typical read queries you expect (e.g., time-range queries, filtering by
                   specific columns) and how your design optimizes for these patterns.
        b. Write Patterns: Explain how frequently new data will be written to the table and any
           strategies to handle high write throughput (e.g., batch writes, upserts).
        c. Concurrency: Discuss how you would handle concurrent reads and writes, ensuring data
           consistency and performance.
        d. Deduplication and Upserts: Explain your approach to managing deduplication and upserts.
        e. Define Structure: The data schema should be structured in a way that is optimized for a
           table

Part B - Build the pipeline to create data in your defined schema

Implement a data pipeline that produces a cleaned dataset matching the schema you defined in
Part A. The solution should be implemented in either Python+Pandas or PySpark and
performs the following operations:

    1. Load and clean the data as a Dataframe to remove any unnecessary information and to ensure
       that the data is in a consistent and well-structured format.

        a. Missing values should be left blank




Page | 1                                                                               Updated Jan 2026
       b. Ensure that any dates and timestamps are converted into a standard dateformat of yyyy-
          MM-dd and yyyy-MM-dd HH:mm:ss for timestamps

       c. Retain information about when the data was processed and the original filename

       d. Bonus point if your script automatically downloads the latest file from the website

   2. The data pipeline should have some basic checks that ensure the integrity of the loaded file. The
      minimum required check is a threshold for number of rows, number of missing values, and that
      the file contains key columns.

   3. Save the resulting DataFrame to a CSV and make sure it's part of your code submission. The
      structure should follow the format you outline in part A.

Technical Requirements
   1. The pipeline must be implemented as a Python pip Package, using Python greater than or equal
      to V3.9.
   2. Must be implemented in either Pandas or PySpark.
   3. Must include appropriate unit and/or integration tests
   4. The location of the input and output files should be as a parameter to the package. With a
      sensible default.
   5. The solution must provide adequate logging for production support to diagnose any issues.
   6. Please include a readme.md with instructions about the solution and how to run it



Additional Notes
The completed solution must include all source code and be able to be compiled from source and
contain an example of a cleaned and prepared CSVs.

The code should be uploaded to a Private repo on Github, please add chriotte and Karunakarunanithi to
the repo and send the link to the repository back via email to chrisottesen@petroineos.co.uk or via the
recruitment agent.




Page | 2                                                                             Updated Jan 2026

