import pandas as pd
from openpyxl import Workbook
import logging
from openpyxl.styles import PatternFill

#TODO: move these to the database
MARKUP = 1.25  # 25% markup
MIN_MARGIN = 25  # minimum margin we can accept in dollars
EXCHANGE_FEES = 0.10  # exchange fees as a percentage


def calculate_list_price(total_price):
    return max(
        (total_price + MIN_MARGIN) * (1 + EXCHANGE_FEES),
        (total_price * MARKUP) * (1 + EXCHANGE_FEES),
    )

def sort_seats(df):
    # Convert 'A1' row values to '1'
    df['row'] = df['row'].replace('A1', '1')
    return df.sort_values(by=["seat_id"])


def get_available_packs(df, pack_size):
    """Groups consecutive available seats into packs of a specified size within each row.

    This function iterates through each unique row in the DataFrame. Within each row, it identifies
    consecutive seats that can form a pack of the given `pack_size`.

    Args:
        df (pd.DataFrame): The input DataFrame containing seat information.
                            It's assumed to have columns named 'row' and 'seat_id'.
        pack_size (int): The desired number of consecutive seats to form a pack.

    Returns:
        list: A list of DataFrames, where each DataFrame represents a pack of
              consecutive seats with the specified `pack_size`.
    """
    available_packs = []
    rows = df["row"].unique()
    #logging.info(f"Processing rows: {rows}")
    
    for row in rows:
        row_seats = df[df["row"] == row].sort_values(by=["seat_number"])
        #logging.info(f"Row {row} has {len(row_seats)} seats")
        #logging.info(f"Row {row} seat_ids: {row_seats['seat_id'].tolist()}")

        # Ensure seat_id is an integer type for the diff operation
        row_seats["seat_number"] = row_seats["seat_number"].astype(int)

        i = 0
        while i <= len(row_seats) - pack_size:
            pack = row_seats.iloc[i : i + pack_size]
            #logging.info(f"Checking pack starting at index {i}: {pack['seat_id'].tolist()}")
            
            differences = pack["seat_number"].diff().iloc[1:]
            #logging.info(f"Differences between seats: {differences.tolist()}")
            
            is_consecutive = (differences == 1).all()
            #logging.info(f"Are seats consecutive? {is_consecutive}")
            
            if is_consecutive:
                available_packs.append(pack)
                #logging.info(f"Found consecutive pack: {pack['seat_id'].tolist()}")
                i += pack_size
            else:
                i += 1
                #logging.info(f"No consecutive pack found, moving to next seat")
    
    logging.debug(f"Total available packs found: {len(available_packs)}")
    return available_packs


def select_target_seat_pack(df, pack_size, cushion_packs, num_chunks=1):
    """Finds target and cushion pack combinations within a group, ensuring no overlap between chunks.

    This function iterates through available packs, grouping them into "chunks".

    Chunk Definition:
        A "chunk" consists of one target pack and its corresponding cushion packs.
         - Target Pack: A consecutive set of `pack_size` seats.
         - Cushion Packs: The `cushion_packs` number of packs (also `pack_size` seats each) immediately preceding the target pack.
        Chunks are non-overlapping, and any seats not forming a complete pack between chunks are ignored.

    For each pack, the function checks if it can be a target by looking for the
    required number of cushion packs before it within a chunk.

    Args:
        df (pd.DataFrame): The input DataFrame.
        pack_size (int): The desired size of each pack.
        cushion_packs (int): The number of cushion packs required before a target.
        num_chunks (int): The number of chunks to return. Defaults to 1.

    Returns:
        list: A list of tuples, each containing:
            - target_pack (pd.DataFrame): A DataFrame representing the target pack.
            - cushion_packs_list (list): A list of DataFrames, each representing a cushion pack associated with the target pack.
    """
    df = sort_seats(df)
    available_packs = get_available_packs(df, pack_size)
    combinations = []
    start_index = 0

    while start_index < len(available_packs) and len(combinations) < num_chunks:
        target_pack = None
        cushion_packs_list = []
        cushion_count = 0
        chunk_found = False

        for j in range(start_index, len(available_packs)):
            pack = available_packs[j]

            if cushion_count < cushion_packs:
                cushion_packs_list.append(pack)
                cushion_count += 1
            else:
                target_pack = pack
                start_index = j + 1
                chunk_found = True
                break

        if chunk_found:
            combinations.append((target_pack, cushion_packs_list))
        else:
            start_index += 1

    return combinations[:num_chunks]


def process_section_group(group, pack_size, cushion_packs):
    """Processes each group to find all target and cushion pack combinations.

    Args:
        group (pd.DataFrame): A group of seats with the same section and seat_price.
        pack_size (int): The desired size of each pack.
        cushion_packs (int): The number of cushion packs required before a target.

    Returns:
        list: A list of dictionaries, one for each combination
    """
    combinations = select_target_seat_pack(group, pack_size, cushion_packs)
    #logging.debug(f"Combinations:\n{combinations}")
    results = []
    try:
        for target_pack, cushions in combinations:
            results.append(
                {
                    "section_id": int(group["section_id"].iloc[0]),
                    "section_code": str(group["section_code"].iloc[0]),
                    "total_price": float(group["total_price"].iloc[0]),
                    "is_tracking": True,
                    "target_seat_pack": target_pack.to_dict("records"),
                    "cushion_packs": [
                        item for sublist in cushions for item in sublist.to_dict("records")
                    ],
                }
            )
    except Exception as e:
        logging.error(f"Error processing section group: {e}")
        return []
    return results



def run_seat_pack_algorithm(df, pack_size, cushion_packs):
    """Groups the DataFrame and applies the seat pack algorithm to each group.

    Args:
        df (pd.DataFrame): The input DataFrame.
        pack_size (int): The desired size of each pack.
        cushion_packs (int): The number of cushion packs required.

    Returns:
        list: A list of results, one dictionary per section group.
    """
    results = []
    grouped = df.groupby(["section_code", "seat_price"])
    for _, group in grouped:
        #logging.debug(f"Processing section group: {group}")
        result = process_section_group(group, pack_size, cushion_packs)
        #logging.debug(f"Result: {result}")
        results.extend(result)
    return results


# for testing/visualisation of algorithm
def export_dataframe_to_excel(
    df, pack_size, cushion_packs, filename="dataframe_output.xlsx"
):
    """Processes the entire DataFrame, colors packs, and exports to an Excel file.

    Main purpose is to visualise the algorithm at work.

    Args:
        df (pd.DataFrame): The input DataFrame with all sections.
        pack_size (int): The size of each pack.
        cushion_packs (int): Number of cushion packs required per target pack.
        filename (str, optional): Name of the output Excel file.
                                   Defaults to "dataframe_output.xlsx".
    """

    wb = Workbook()
    ws = wb.active

    ws.append(["section_code", "row", "seat_label", "seat_price", "Pack Type"])

    green_fill = PatternFill(
        start_color="00FF00", end_color="00FF00", fill_type="solid"
    )
    red_fill = PatternFill(start_color="FF0000", end_color="FF0000", fill_type="solid")

    # Sort the DataFrame for consistent output
    df = df.sort_values(by=["section_code", "row", "seat_label"])

    for index, row in df.iterrows():
        is_cushion, is_target = False, False

        for section_group in run_seat_pack_algorithm(df, pack_size, cushion_packs):
            for target_pack in section_group.get("target_seat_pack", []):
                if (
                    row["seat_label"] == target_pack["seat_label"]
                    and row["row"] == target_pack["row"]
                ):
                    is_target = True
                    break
            for cushion_pack in section_group.get("cushion_packs", []):
                if (
                    row["seat_label"] == cushion_pack["seat_label"]
                    and row["row"] == cushion_pack["row"]
                ):
                    is_cushion = True
                    break
            if is_target or is_cushion:
                break  # No need to check other sections

        pack_type = "Target" if is_target else "Cushion" if is_cushion else "None"
        ws.append(
            [
                row["section_code"],
                row["row"],
                row["seat_label"],
                row["seat_price"],
                pack_type,
            ]
        )

        current_row = ws.max_row
        if is_cushion:
            for col in range(1, 6):
                ws.cell(row=current_row, column=col).fill = green_fill
        elif is_target:
            for col in range(1, 6):
                ws.cell(row=current_row, column=col).fill = red_fill

    wb.save(filename)


if __name__ == "__main__":
    from pprint import pp
    import time

    df = pd.read_pickle("test_data/available-seats-data-1724967681.pkl")
    pack_size = 4
    cushion_packs = 3

    x = run_seat_pack_algorithm(df, pack_size, cushion_packs)
    pp(x)

    export_dataframe_to_excel(
        df, pack_size, cushion_packs, f"TEST_{int(time.time())}.xlsx"
    )
