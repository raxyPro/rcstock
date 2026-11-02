"""Create the FO database and delete archived 2024–2025 rows in batches."""

from getpass import getpass
from time import sleep

import mysql.connector


MYSQL_CONFIG = {
    "host": "localhost",
    "user": "root",
    "port": 3306,
}

DATABASE_NAME = "stock_fo_data"
BATCH_SIZE = 50_000


def create_database() -> None:
    """Create the FO database if it does not already exist."""
    connection = mysql.connector.connect(**MYSQL_CONFIG, autocommit=True)
    try:
        with connection.cursor() as cursor:
            cursor.execute(
                f"CREATE DATABASE IF NOT EXISTS `{DATABASE_NAME}` "
                "CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci"
            )
        print(f"Database `{DATABASE_NAME}` is ready.", flush=True)
    finally:
        connection.close()


def delete_old_fo_records() -> None:
    """Delete 2024–2025 rows in batches, retrying lock conflicts."""
    connection = mysql.connector.connect(**MYSQL_CONFIG, autocommit=False)
    total_deleted = 0
    batch_number = 0
    max_retries = 5

    try:
        with connection.cursor() as cursor:
            cursor.execute(
                "SELECT 1 FROM "
                "stock_fo_data.tblfo_backup_20260925 LIMIT 1"
            )
            if cursor.fetchone() is None:
                raise RuntimeError("Backup table is empty. Deletion stopped.")

            connection.commit()

            while True:
                for attempt in range(max_retries + 1):
                    try:
                        cursor.execute(
                            """
                            DELETE FROM stockdata.tblfo
                            WHERE dt >= %s
                              AND dt < %s
                            LIMIT %s
                            """,
                            ("2024-01-01", "2026-01-01", BATCH_SIZE),
                        )
                        deleted = cursor.rowcount
                        connection.commit()
                        break

                    except mysql.connector.Error as error:
                        connection.rollback()

                        # Retry deadlocks and lock-wait timeouts only.
                        if error.errno not in (1213, 1205):
                            raise

                        if attempt == max_retries:
                            raise

                        delay = min(2 ** (attempt + 1), 30)
                        print(
                            f"Lock conflict ({error.errno}). "
                            f"Retry {attempt + 1}/{max_retries} "
                            f"in {delay} seconds...",
                            flush=True,
                        )
                        sleep(delay)

                if deleted == 0:
                    break

                batch_number += 1
                total_deleted += deleted
                print(
                    f"Batch {batch_number}: deleted {deleted:,} rows | "
                    f"Total committed this run: {total_deleted:,}",
                    flush=True,
                )
                sleep(0.5)

        print(f"Finished. Deleted {total_deleted:,} rows in this run.", flush=True)

    except (Exception, KeyboardInterrupt):
        connection.rollback()
        print(
            "\nStopped. Previously committed batches remain deleted. "
            "Rerun to continue.",
            flush=True,
        )
        raise
    finally:
        connection.close()

if __name__ == "__main__":
    MYSQL_CONFIG["password"] = getpass("MySQL password: ")

    try:
        #create_database()
        delete_old_fo_records()
    except KeyboardInterrupt:
        print("Cancelled.", flush=True)
    except (mysql.connector.Error, RuntimeError) as error:
        print(f"Error: {error}", flush=True)
        raise SystemExit(1)
