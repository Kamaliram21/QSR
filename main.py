import csv
import logging
import math
from pathlib import Path
from datetime import datetime

# ==========================================================
# 1. FOLDER PATHS AND FILE CONFIGURATION
# ==========================================================

BASE_DIR = Path(__file__).resolve().parent

INPUT_DIR = BASE_DIR / "input"
OUTPUT_DIR = BASE_DIR / "output"

INVENTORY_FILE = INPUT_DIR / "inventory_details.csv"
SYSTEM_FILE = INPUT_DIR / "system_transaction.csv"
REFERENCE_FILE = INPUT_DIR / "reference_records.csv"
HISTORY_FILE = INPUT_DIR / "historical_consumption.csv"
WASTAGE_FILE = INPUT_DIR / "wastage_records.csv"
DELIVERY_FILE = INPUT_DIR / "delivery_records.csv"
SALES_FILE = INPUT_DIR / "sales_preparation_records.csv"

REPORT_FILE = OUTPUT_DIR / "inventory_report.txt"
LOG_FILE = OUTPUT_DIR / "inventory.log"

OUTPUT_DIR.mkdir(parents=True, exist_ok=True)


# ==========================================================
# 2. LOGGING CONFIGURATION
# ==========================================================

logging.basicConfig(
    filename=LOG_FILE,
    level=logging.INFO,
    format="%(asctime)s - %(levelname)s - %(message)s",
    force=True
)

# ==========================================================
# 3. CUSTOM EXCEPTION
# ==========================================================
class InventoryDataError(Exception):
    """Raised when inventory data is invalid."""
    pass

# ==========================================================
# 4. COMMON CSV READING FUNCTION
# ==========================================================

def read_csv_file(filename, required_columns):

    try:
        with open(
            filename,
            "r",
            newline="",
            encoding="utf-8-sig"
        ) as file:

            reader = csv.DictReader(file)

            print("\n--------------------------------")
            print("FILE:", filename.resolve())
            print("HEADERS:", reader.fieldnames)
            print("--------------------------------")

            if not reader.fieldnames:
                raise InventoryDataError(
                    f"{filename.name} is empty."
                )

            # Remove extra spaces and normalize headers
            reader.fieldnames = [
                name.strip().lower()
                for name in reader.fieldnames
            ]

            missing = set(required_columns) - set(reader.fieldnames)

            if missing:
                raise InventoryDataError(
                    f"Missing columns in {filename.name}: {missing}"
                )

            return list(reader)

    except (FileNotFoundError, PermissionError, OSError):
        raise


# ==========================================================
# 5. DATA VALIDATION FUNCTIONS
# ==========================================================

def validate_date(date_value):

    try:
        datetime.strptime(date_value, "%Y-%m-%d")

    except ValueError:
        raise InventoryDataError(
            f"Invalid date format: {date_value}. Use YYYY-MM-DD."
        )


def read_inventory_details():

    rows = read_csv_file(
        INVENTORY_FILE,
        [
            "item",
            "opening_stock",
            "physical_stock",
            "normal_daily_consumption"
        ]
    )

    inventory = []
    seen_items = set()

    for row in rows:

        item = row["item"].strip()

        if not item:
            raise InventoryDataError("Item name cannot be empty.")

        if item in seen_items:
            raise InventoryDataError(
                f"Duplicate inventory item: {item}"
            )

        seen_items.add(item)

        try:
            opening = int(row["opening_stock"])
            physical = int(row["physical_stock"])
            normal = int(row["normal_daily_consumption"])

        except ValueError:
            raise InventoryDataError(
                f"Invalid numeric data for {item}."
            )

        if min(opening, physical, normal) < 0:
            raise InventoryDataError(
                f"Negative inventory quantity for {item}."
            )

        inventory.append({
            "item": item,
            "opening": opening,
            "physical": physical,
            "normal": normal
        })

    if not inventory:
        raise InventoryDataError("No inventory records found.")

    return inventory


def read_transactions(filename):

    rows = read_csv_file(
        filename,
        ["id", "item", "type", "qty", "date"]
    )

    transactions = []

    for row_number, row in enumerate(rows, start=2):

        # Check for missing values
        for column in ["id", "item", "type", "qty", "date"]:

            if row.get(column) is None or not row[column].strip():

                raise InventoryDataError(
                    f"Missing value in {filename.name}, "
                    f"row {row_number}, column '{column}'."
                )

        tid = row["id"].strip()
        item = row["item"].strip()
        transaction_type = row["type"].strip().upper()

        if transaction_type not in ("IN", "OUT"):
            raise InventoryDataError(
                f"Invalid transaction type: {tid}"
            )

        try:
            quantity = int(row["qty"])

        except ValueError:
            raise InventoryDataError(
                f"Invalid quantity in transaction {tid}."
            )

        if quantity <= 0:
            raise InventoryDataError(
                f"Quantity must be positive: {tid}"
            )

        date_value = row["date"].strip()
        validate_date(date_value)

        transactions.append({
            "id": tid,
            "item": item,
            "type": transaction_type,
            "qty": quantity,
            "date": date_value
        })

    return transactions


def read_historical_consumption():
    rows = read_csv_file(
        HISTORY_FILE,
        ["item", "date", "quantity"]
    )

    history = {}

    for row in rows:

        item = row["item"].strip()
        date_value = row["date"].strip()

        if not item:
            raise InventoryDataError(
                "Historical item name cannot be empty."
            )

        validate_date(date_value)

        try:
            quantity = int(row["quantity"])

        except ValueError:
            raise InventoryDataError(
                f"Invalid historical quantity for {item}."
            )

        if quantity < 0:
            raise InventoryDataError(
                "Historical quantity cannot be negative."
            )

        history.setdefault(item, []).append(quantity)

    for item, values in history.items():

        if len(values) < 1:
            raise InventoryDataError(
                f"{item} requires at least 1 historical record."
            )

    return history


def read_wastage_records():

    rows = read_csv_file(
        WASTAGE_FILE,
        [
            "item",
            "date",
            "quantity",
            "reason",
            "recorded_in_system"
        ]
    )

    records = []

    for row in rows:

        item = row["item"].strip()
        date_value = row["date"].strip()
        reason = row["reason"].strip()
        recorded = row["recorded_in_system"].strip().upper()

        validate_date(date_value)

        try:
            quantity = int(row["quantity"])

        except ValueError:
            raise InventoryDataError(
                f"Invalid wastage quantity for {item}."
            )

        if not item or not reason or quantity <= 0:
            raise InventoryDataError(
                "Invalid wastage record."
            )

        if recorded not in ("YES", "NO"):
            raise InventoryDataError(
                "recorded_in_system must be YES or NO."
            )

        records.append({
            "item": item,
            "date": date_value,
            "qty": quantity,
            "reason": reason,
            "recorded": recorded
        })

    return records


def read_delivery_records():

    rows = read_csv_file(
        DELIVERY_FILE,
        [
            "delivery_id",
            "transaction_id",
            "item",
            "quantity",
            "date"
        ]
    )

    records = []

    for row in rows:

        delivery_id = row["delivery_id"].strip()
        transaction_id = row["transaction_id"].strip()
        item = row["item"].strip()
        date_value = row["date"].strip()

        validate_date(date_value)

        try:
            quantity = int(row["quantity"])

        except ValueError:
            raise InventoryDataError(
                f"Invalid delivery quantity: {delivery_id}"
            )

        if (
            not delivery_id
            or not transaction_id
            or not item
            or quantity <= 0
        ):
            raise InventoryDataError(
                "Invalid delivery record."
            )

        records.append({
            "delivery_id": delivery_id,
            "transaction_id": transaction_id,
            "item": item,
            "qty": quantity,
            "date": date_value
        })

    return records


def read_sales_records():

    rows = read_csv_file(
        SALES_FILE,
        ["item", "date", "expected_usage"]
    )

    records = []

    for row in rows:

        item = row["item"].strip()
        date_value = row["date"].strip()

        validate_date(date_value)

        try:
            quantity = int(row["expected_usage"])

        except ValueError:
            raise InventoryDataError(
                f"Invalid expected usage for {item}."
            )

        if not item or quantity < 0:
            raise InventoryDataError(
                "Invalid sales/preparation record."
            )

        records.append({
            "item": item,
            "date": date_value,
            "qty": quantity
        })

    return records


# ==========================================================
# 6. BASE CLASS
# ==========================================================

class InventoryBase:

    def __init__(
        self,
        item,
        opening,
        physical,
        normal
    ):

        self.item = item
        self.opening_stock = opening
        self.physical_stock = physical
        self.normal_consumption = normal


def is_duplicate(value, values):
    for existing_value in values:
        if existing_value == value:
            return True

    return False


# ==========================================================
# 7. MAIN INVENTORY ANALYZER CLASS
# ==========================================================

class InventoryAnalyzer(InventoryBase):

    def __init__(self, item, opening, physical, normal):

        super().__init__(item, opening, physical, normal)

        self.duplicates = []
        self.missing = []
        self.unverified = []
        self.mismatches = []

        self.delivery_issues = []
        self.sales_issues = []

        self.wastage_total = 0
        self.unrecorded_wastage = 0
        self.spoilage_total = 0

        self.incoming = 0
        self.outgoing = 0

        self.expected_stock = 0
        self.difference = 0

        self.actual_consumption = 0
        self.historical_mean = 0
        self.standard_deviation = 0
        self.z_score = 0
        self.unusual_consumption = False

        self.sales_usage_gap = 0
        self.reasons = []

    # ------------------------------------------------------
    # 7.1 DUPLICATE TRANSACTION DETECTION
    # ------------------------------------------------------

    def detect_duplicates(self, transactions):

        seen_ids = []
        valid = []

        self.duplicates = []

        for transaction in transactions:

            tid = transaction["id"]

            if is_duplicate(tid, seen_ids):

                self.duplicates.append(tid)

                logging.warning(
                    "Duplicate transaction: %s", tid
                )

            else:

                seen_ids.append(tid)
                valid.append(transaction)

        return valid

    # ------------------------------------------------------
    # 7.2 MISSING AND UNVERIFIED TRANSACTIONS
    # ------------------------------------------------------

    def detect_missing(self, system, reference):

        system_ids = {t["id"] for t in system}
        reference_ids = {t["id"] for t in reference}

        self.missing = sorted(
            reference_ids - system_ids
        )

        self.unverified = sorted(
            system_ids - reference_ids
        )

        for tid in self.missing:

            logging.warning(
                "Missing system transaction: %s", tid
            )

        for tid in self.unverified:

            logging.warning(
                "Unverified system transaction: %s", tid
            )

    # ------------------------------------------------------
    # 7.3 TRANSACTION DETAIL MISMATCH
    # ------------------------------------------------------

    def detect_transaction_mismatch(self, system, reference):

        self.mismatches = []

        system_dict = {t["id"]: t for t in system}
        reference_dict = {t["id"]: t for t in reference}

        for tid in system_dict.keys() & reference_dict.keys():

            s = system_dict[tid]
            r = reference_dict[tid]

            if (
                s["item"] != r["item"]
                or s["type"] != r["type"]
                or s["qty"] != r["qty"]
                or s["date"] != r["date"]
            ):

                self.mismatches.append(tid)

                logging.warning(
                    "Transaction detail mismatch: %s", tid
                )

    # ------------------------------------------------------
    # 7.4 EXPECTED STOCK CALCULATION
    # ------------------------------------------------------

    def calculate_stock(self, transactions):

        self.incoming = sum(
            t["qty"] for t in transactions
            if t["type"] == "IN"
        )

        self.outgoing = sum(
            t["qty"] for t in transactions
            if t["type"] == "OUT"
        )

        self.expected_stock = (
            self.opening_stock
            + self.incoming
            - self.outgoing
        )

        self.difference = (
            self.physical_stock - self.expected_stock
        )

        logging.info(
            "%s expected stock: %s",
            self.item,
            self.expected_stock
        )

        return self.incoming, self.outgoing

    # ------------------------------------------------------
    # 7.5 HISTORICAL MEAN AND STANDARD DEVIATION
    # ------------------------------------------------------

    def calculate_statistics(self, history):

        total = 0

        for value in history:
            total += value

        count = len(history)

        if count == 0:
            raise InventoryDataError(
                f"No historical consumption records for {self.item}."
            )

        self.historical_mean = total / count

        squared_difference = 0

        for value in history:

            difference = value - self.historical_mean

            squared_difference += difference ** 2

        variance = squared_difference / count

        self.standard_deviation = math.sqrt(variance)

        return self.historical_mean, self.standard_deviation

    # ------------------------------------------------------
    # 7.6 UNUSUAL CONSUMPTION DETECTION USING Z-SCORE
    # ------------------------------------------------------

    def check_consumption(self, transactions, history):

        daily_consumption = {}

        for transaction in transactions:

            if transaction["type"] == "OUT":

                date_value = transaction["date"]

                daily_consumption[date_value] = (
                    daily_consumption.get(date_value, 0)
                    + transaction["qty"]
                )

        self.calculate_statistics(history)

        self.actual_consumption = max(
            daily_consumption.values(),
            default=0
        )

        if self.standard_deviation == 0:

            self.z_score = 0

            self.unusual_consumption = (
                self.actual_consumption > self.historical_mean
            )

        else:

            self.z_score = (
                self.actual_consumption - self.historical_mean
            ) / self.standard_deviation

            self.unusual_consumption = (
                self.z_score >= 3
            )

        if self.unusual_consumption:
            logging.warning(
                "Unusual daily consumption for %s: %s, Z-score: %.2f",
                self.item,
                self.actual_consumption,
                self.z_score
            )

    # ------------------------------------------------------
    # 7.7 FOOD WASTAGE AND SPOILAGE ANALYSIS
    # ------------------------------------------------------

    def analyze_wastage(self, records):

        self.wastage_total = sum(
            r["qty"] for r in records
        )

        self.unrecorded_wastage = sum(
            r["qty"] for r in records
            if r["recorded"] == "NO"
        )

        self.spoilage_total = sum(
            r["qty"] for r in records
            if any(
                word in r["reason"].lower()
                for word in ["spoil", "expired", "damage"]
            )
        )

        if self.unrecorded_wastage > 0:

            logging.warning(
                "Unrecorded wastage for %s: %s",
                self.item,
                self.unrecorded_wastage
            )

    # ------------------------------------------------------
    # 7.8 DELIVERY VERIFICATION
    # ------------------------------------------------------

    def analyze_deliveries(self, deliveries, system):

        self.delivery_issues = []

        system_in = {
            t["id"]: t for t in system
            if t["type"] == "IN"
        }

        for delivery in deliveries:

            tid = delivery["transaction_id"]

            transaction = system_in.get(tid)

            if transaction is None:

                self.delivery_issues.append(
                    f"Delivery {delivery['delivery_id']} "
                    f"not found as an incoming transaction."
                )

            elif (
                transaction["qty"] != delivery["qty"]
                or transaction["item"] != delivery["item"]
                or transaction["date"] != delivery["date"]
            ):

                self.delivery_issues.append(
                    f"Delivery {delivery['delivery_id']} "
                    f"does not match system transaction {tid}."
                )

        for issue in self.delivery_issues:

            logging.warning(
                "Delivery discrepancy for %s: %s",
                self.item,
                issue
            )

    # ------------------------------------------------------
    # 7.9 SALES AND PREPARATION VERIFICATION
    # ------------------------------------------------------

    def analyze_sales(self, sales, system):

        self.sales_issues = []
        self.sales_usage_gap = 0

        recorded_outgoing = {}

        for transaction in system:

            if transaction["type"] == "OUT":

                date_value = transaction["date"]

                recorded_outgoing[date_value] = (
                    recorded_outgoing.get(date_value, 0)
                    + transaction["qty"]
                )

        for record in sales:

            date_value = record["date"]
            expected = record["qty"]

            actual = recorded_outgoing.get(date_value, 0)

            if expected > actual:

                gap = expected - actual

                self.sales_usage_gap += gap

                self.sales_issues.append(
                    f"{date_value}: Expected usage {expected}, "
                    f"recorded outgoing {actual}. "
                    f"Possible missing usage: {gap}."
                )

            elif actual > expected:

                self.sales_issues.append(
                    f"{date_value}: Recorded outgoing {actual} "
                    f"exceeds expected usage {expected}."
                )

        for issue in self.sales_issues:

            logging.warning(
                "Sales/usage discrepancy for %s: %s",
                self.item,
                issue
            )

    # ------------------------------------------------------
    # 7.10 POSSIBLE ROOT CAUSE IDENTIFICATION
    # ------------------------------------------------------

    def find_reasons(self):

        self.reasons = []

        if self.difference < 0:

            self.reasons.append(
                "Physical stock is lower than system stock. "
                "A stock shortage exists."
            )

        elif self.difference > 0:

            self.reasons.append(
                "Physical stock is higher than system stock. "
                "An excess stock discrepancy exists."
            )

        if self.missing:

            self.reasons.append(
                "Missing outgoing or incoming transactions "
                "may have caused incorrect stock records."
            )

        if self.duplicates:

            self.reasons.append(
                "Duplicate transactions may have caused "
                "incorrect stock calculations."
            )

        if self.unverified:

            self.reasons.append(
                "System transactions are not available in "
                "the reference records and require verification."
            )

        if self.mismatches:

            self.reasons.append(
                "Transaction quantities, dates or types "
                "differ from verified reference records."
            )

        if self.unrecorded_wastage:

            self.reasons.append(
                f"{self.unrecorded_wastage} units of wastage "
                "were not recorded in the inventory system."
            )

        if self.spoilage_total:

            self.reasons.append(
                f"{self.spoilage_total} units were reported "
                "as spoiled, expired or damaged."
            )

        if self.delivery_issues:

            self.reasons.append(
                "Supplier delivery records do not completely "
                "match incoming inventory transactions."
            )

        if self.sales_issues:

            self.reasons.append(
                "Sales/preparation usage differs from "
                "recorded outgoing stock."
            )

        if self.unusual_consumption:

            self.reasons.append(
                "Daily consumption exceeds the historical "
                "95th-percentile threshold."
            )

        if self.difference < 0:

            unexplained = max(
                0,
                abs(self.difference) - self.unrecorded_wastage
            )

            if unexplained > 0:

                self.reasons.append(
                    f"{unexplained} units remain unexplained "
                    "after accounting for unrecorded wastage. "
                    "Further investigation is required."
                )

        if not self.reasons:

            self.reasons.append(
                "No significant inventory discrepancy detected."
            )

        return self.reasons

    # ------------------------------------------------------
    # 7.11 CORRECTIVE ACTIONS
    # ------------------------------------------------------

    def corrective_actions(self):

        actions = []

        if self.difference != 0:

            actions.append(
                "Perform a second physical stock count."
            )

        if self.missing or self.unverified or self.mismatches:

            actions.append(
                "Verify system transactions against source records."
            )

        if self.duplicates:

            actions.append(
                "Check repeated transaction IDs and reverse "
                "confirmed duplicate entries."
            )

        if self.unrecorded_wastage or self.spoilage_total:

            actions.append(
                "Verify wastage, spoilage and damaged stock records."
            )

        if self.delivery_issues:

            actions.append(
                "Check supplier invoices and delivery documents."
            )

        if self.sales_issues:

            actions.append(
                "Compare sales records, recipes and ingredient usage."
            )

        if self.unusual_consumption:

            actions.append(
                "Investigate unusually high daily consumption."
            )

        if self.difference < 0:

            actions.append(
                "Investigate unexplained stock shortages."
            )

        if not actions:

            actions.append(
                "Continue routine inventory monitoring."
            )

        return actions

    # ------------------------------------------------------
    # 7.12 RISK CLASSIFICATION
    # ------------------------------------------------------

    def classify_risk(self):

        if (
            self.missing
            or self.duplicates
            or self.unverified
            or self.mismatches
            or self.delivery_issues
            or self.sales_issues
            or self.unusual_consumption
        ):

            return "HIGH"

        elif (
            self.difference != 0
            or self.unrecorded_wastage > 0
            or self.spoilage_total > 0
        ):

            return "MEDIUM"

        return "LOW"


# ==========================================================
# 8. QSR SPECIALIZED CLASS
# ==========================================================

class QSRInventoryAnalyzer(InventoryAnalyzer):

    def industry_reasons(self):

        return [
            "Check ingredient usage during food preparation.",
            "Verify recipe quantities and kitchen wastage.",
            "Inspect expired and damaged food ingredients."
        ]

    def corrective_actions(self):

        actions = super().corrective_actions()

        actions.append(
            "Compare ingredient consumption with restaurant sales."
        )

        return actions


# ==========================================================
# 9. OBJECT CREATION FUNCTION
# ==========================================================

def create_analyzer(record):

    return QSRInventoryAnalyzer(
        record["item"],
        record["opening"],
        record["physical"],
        record["normal"]
    )


# ==========================================================
# 10. REPORT GENERATION FUNCTION
# ==========================================================

def generate_report(results):

    with open(
        REPORT_FILE,
        "w",
        encoding="utf-8"
    ) as file:

        file.write(
            "QSR INVENTORY MISMATCH AND ROOT CAUSE REPORT\n"
        )

        file.write("=" * 65 + "\n")

        file.write(
            f"Report generated: {datetime.now()}\n"
        )

        file.write(
            f"Total items analysed: {len(results)}\n"
        )

        for result in results:

            analyzer = result["analyzer"]

            file.write("\n\nITEM: " + analyzer.item + "\n")

            file.write("-" * 55 + "\n")

            file.write("\nSTOCK ANALYSIS\n")

            file.write(
                f"Opening stock: {analyzer.opening_stock}\n"
            )

            file.write(
                f"Incoming stock: {analyzer.incoming}\n"
            )

            file.write(
                f"Outgoing stock: {analyzer.outgoing}\n"
            )

            file.write(
                f"Expected stock: {analyzer.expected_stock}\n"
            )

            file.write(
                f"Physical stock: {analyzer.physical_stock}\n"
            )

            file.write(
                f"Stock difference: {analyzer.difference}\n"
            )

            file.write("\nTRANSACTION ANALYSIS\n")

            file.write(
                f"Duplicate IDs: {analyzer.duplicates}\n"
            )

            file.write(
                f"Missing IDs: {analyzer.missing}\n"
            )

            file.write(
                f"Unverified IDs: {analyzer.unverified}\n"
            )

            file.write(
                f"Transaction mismatches: "
                f"{analyzer.mismatches}\n"
            )

            file.write("\nCONSUMPTION ANALYSIS\n")

            file.write(
                f"Normal daily consumption: "
                f"{analyzer.normal_consumption}\n"
            )

            file.write(
                f"Maximum recorded daily consumption: "
                f"{analyzer.actual_consumption}\n"
            )

            file.write(
                f"Historical mean consumption: "
                f"{analyzer.historical_mean:.2f}\n"
            )

            file.write(
                f"Historical standard deviation: "
                f"{analyzer.standard_deviation:.2f}\n"
            )

            file.write(
                f"Calculated Z-score: "
                f"{analyzer.z_score:.2f}\n"
            )

            file.write(
                f"Unusual consumption: "
                f"{analyzer.unusual_consumption}\n"
            )

            file.write("\nWASTAGE AND SPOILAGE ANALYSIS\n")

            file.write(
                f"Total recorded wastage: "
                f"{analyzer.wastage_total}\n"
            )

            file.write(
                f"Unrecorded wastage: "
                f"{analyzer.unrecorded_wastage}\n"
            )

            file.write(
                f"Spoiled/damaged quantity: "
                f"{analyzer.spoilage_total}\n"
            )

            file.write("\nDELIVERY ANALYSIS\n")

            if analyzer.delivery_issues:

                for issue in analyzer.delivery_issues:

                    file.write(f"- {issue}\n")

            else:

                file.write(
                    "No delivery discrepancies detected.\n"
                )

            file.write("\nSALES AND PREPARATION ANALYSIS\n")

            if analyzer.sales_issues:

                for issue in analyzer.sales_issues:

                    file.write(f"- {issue}\n")

            else:

                file.write(
                    "No sales/usage discrepancies detected.\n"
                )

            file.write("\nPOSSIBLE ROOT CAUSES\n")

            for reason in analyzer.find_reasons():

                file.write(f"- {reason}\n")

            if hasattr(analyzer, "industry_reasons"):

                file.write("\nQSR INDUSTRY CHECKLIST\n")

                for item_reason in analyzer.industry_reasons():

                    file.write(f"- {item_reason}\n")

            file.write("\nRECOMMENDED ACTIONS\n")

            for action in analyzer.corrective_actions():

                file.write(f"- {action}\n")

            file.write("\nRISK CLASSIFICATION\n")

            file.write(
                f"Risk Level: {analyzer.classify_risk()}\n"
            )

        file.write("\n\nEND OF REPORT\n")

    logging.info(
        "Inventory report generated successfully."
    )

    print("\n========================================")
    print("INVENTORY ANALYSIS COMPLETED")
    print("========================================")

    print("Total items analysed:", len(results))

    print("Report:", REPORT_FILE)

    print("Log:", LOG_FILE)


# ==========================================================
# 11. MAIN FUNCTION
# ==========================================================

def main():

    try:

        logging.info("Inventory analysis started.")

        print("\nQSR INVENTORY MISMATCH DETECTION SYSTEM")
        print("=" * 45)

        # --------------------------------------------------
        # 11.1 READ ALL INPUT CSV FILES
        # --------------------------------------------------

        inventory = read_inventory_details()

        system = read_transactions(SYSTEM_FILE)

        reference = read_transactions(REFERENCE_FILE)

        history = read_historical_consumption()

        wastage = read_wastage_records()

        deliveries = read_delivery_records()

        sales = read_sales_records()

        # --------------------------------------------------
        # 11.2 VALIDATE ITEM NAMES
        # --------------------------------------------------

        item_names = {
            record["item"] for record in inventory
        }

        all_records = system + reference

        for transaction in all_records:

            if transaction["item"] not in item_names:

                raise InventoryDataError(
                    f"Unknown transaction item: "
                    f"{transaction['item']}"
                )

        for item in item_names:

            if item not in history:

                raise InventoryDataError(
                    f"Historical records missing for {item}."
                )

        for collection in (wastage, deliveries, sales):

            for record in collection:

                if record["item"] not in item_names:

                    raise InventoryDataError(
                        f"Unknown item in supporting records: "
                        f"{record['item']}"
                    )

        # --------------------------------------------------
        # 11.3 PROCESS EACH INVENTORY ITEM
        # --------------------------------------------------

        results = []

        for record in inventory:

            item = record["item"]

            print("\nAnalysing item:", item)

            logging.info(
                "Processing inventory item: %s",
                item
            )

            item_system = [
                t for t in system
                if t["item"] == item
            ]

            item_reference = [
                t for t in reference
                if t["item"] == item
            ]

            item_wastage = [
                w for w in wastage
                if w["item"] == item
            ]

            item_deliveries = [
                d for d in deliveries
                if d["item"] == item
            ]

            item_sales = [
                s for s in sales
                if s["item"] == item
            ]

            analyzer = create_analyzer(record)

            # 1. DUPLICATE TRANSACTION DETECTION
            valid_transactions = analyzer.detect_duplicates(
                item_system
            )

            # 2. MISSING AND UNVERIFIED TRANSACTIONS
            analyzer.detect_missing(
                valid_transactions,
                item_reference
            )

            # 3. TRANSACTION DETAIL MISMATCH
            analyzer.detect_transaction_mismatch(
                valid_transactions,
                item_reference
            )

            # 4. EXPECTED STOCK CALCULATION
            analyzer.calculate_stock(
                valid_transactions
            )

            # 5. UNUSUAL CONSUMPTION DETECTION
            analyzer.check_consumption(
                valid_transactions,
                history[item]
            )

            # 6. WASTAGE AND SPOILAGE ANALYSIS
            analyzer.analyze_wastage(
                item_wastage
            )

            # 7. SUPPLIER DELIVERY VERIFICATION
            analyzer.analyze_deliveries(
                item_deliveries,
                valid_transactions
            )

            # 8. SALES AND PREPARATION VERIFICATION
            analyzer.analyze_sales(
                item_sales,
                valid_transactions
            )

            results.append({
                "analyzer": analyzer
            })

            print(
                "Expected stock:",
                analyzer.expected_stock
            )

            print(
                "Physical stock:",
                analyzer.physical_stock
            )

            print(
                "Stock difference:",
                analyzer.difference
            )

            print(
                "Risk level:",
                analyzer.classify_risk()
            )

        # --------------------------------------------------
        # 11.4 GENERATE FINAL INVENTORY REPORT
        # --------------------------------------------------

        generate_report(results)

        logging.info(
            "Inventory analysis completed successfully."
        )

    # ------------------------------------------------------
    # 11.5 ERROR HANDLING
    # ------------------------------------------------------

    except FileNotFoundError as error:

        print("\nFile not found:", error.filename)

        logging.exception("Input file missing.")

    except InventoryDataError as error:

        print("\nInventory validation error:", error)

        logging.exception("Inventory validation failed.")

    except ValueError as error:

        print("\nInvalid data:", error)

        logging.exception("Invalid data error.")

    except PermissionError as error:

        print("\nPermission denied:", error)

        logging.exception("Permission error.")

    except OSError as error:

        print("\nFile handling error:", error)

        logging.exception("File handling error.")

    except Exception as error:

        print("\nUnexpected error:", error)

        logging.exception("Unexpected application error.")


# ==========================================================
# 12. PROGRAM EXECUTION
# ==========================================================

if __name__ == "__main__":

    main()