import random
from collections import defaultdict

def parse_evrp_file(filepath):
    """Parse file EVRP dan extract informasi depot, customer, station, dan koordinat."""
    coords = {}
    depot = []
    customers = []
    stations = []
    demands = {}
    vehicles = 0
    capacity = 0
    energy_capacity = 0
    
    with open(filepath, 'r') as f:
        lines = f.readlines()
        
        # Parse header
        for line in lines:
            if line.startswith('VEHICLES:'):
                vehicles = int(line.split(':')[1].strip())
            elif line.startswith('CAPACITY:'):
                capacity = int(line.split(':')[1].strip())
            elif line.startswith('ENERGY_CAPACITY:'):
                energy_capacity = int(line.split(':')[1].strip())
        
        # Parse NODE_COORD_SECTION
        node_section = False
        for line in lines:
            if line.strip() == 'NODE_COORD_SECTION':
                node_section = True
                continue
            if node_section:
                if line.strip() == '' or line.strip() == 'DEMAND_SECTION':
                    node_section = False
                    break
                parts = line.strip().split()
                if len(parts) >= 3:
                    node_id = int(parts[0])
                    x = float(parts[1])
                    y = float(parts[2])
                    coords[node_id] = (x, y)
        
        # Parse DEMAND_SECTION
        demand_section = False
        for line in lines:
            if line.strip() == 'DEMAND_SECTION':
                demand_section = True
                continue
            if demand_section:
                if line.strip() == '' or line.strip() == 'STATIONS_COORD_SECTION':
                    demand_section = False
                    break
                parts = line.strip().split()
                if len(parts) >= 2:
                    node_id = int(parts[0])
                    demand = int(parts[1])
                    demands[node_id] = demand
        
        # Parse DEPOT_SECTION
        depot_section = False
        for line in lines:
            if line.strip() == 'DEPOT_SECTION':
                depot_section = True
                continue
            if depot_section:
                if line.strip() == '-1' or line.strip() == 'EOF':
                    break
                if line.strip().isdigit():
                    depot.append(int(line.strip()))
        
        # Parse STATIONS_COORD_SECTION
        station_section = False
        station_ids = []
        for line in lines:
            if line.strip() == 'STATIONS_COORD_SECTION':
                station_section = True
                continue
            if station_section:
                if line.strip() == '' or line.strip() == 'DEPOT_SECTION':
                    break
                if line.strip().isdigit():
                    station_ids.append(int(line.strip()))
        
        # Customer = node yang bukan depot dan bukan station
        all_nodes = set(coords.keys())
        customer_nodes = all_nodes - set(depot) - set(station_ids)
        customers = sorted(list(customer_nodes))
        stations = sorted(station_ids)
    
    return {
        'coords': coords,
        'depot': sorted(depot),
        'customers': customers,
        'stations': stations,
        'demands': demands,
        'vehicles': vehicles,
        'capacity': capacity,
        'energy_capacity': energy_capacity
    }


def calculate_distance(coords, node1, node2):
    """Calculate Euclidean distance between two nodes."""
    x1, y1 = coords[node1]
    x2, y2 = coords[node2]
    return ((x1 - x2) ** 2 + (y1 - y2) ** 2) ** 0.5


def find_nearest_station(coords, current_node, stations):
    """Find the nearest charging station to the current node."""
    min_dist = float('inf')
    nearest_station = None
    
    for station in stations:
        dist = calculate_distance(coords, current_node, station)
        if dist < min_dist:
            min_dist = dist
            nearest_station = station
    
    return nearest_station


def generate_initial_chromosome(evrp_data):
    """Bangkitkan satu kromosom awal dengan format: [1, 2, 3, 1, '|', 31, 4, 5, 31, ...]
    dengan mempertimbangkan energy capacity dan capacity constraint, serta menambahkan charging stations jika diperlukan.
    Ensures ALL customers are assigned to routes."""
    depot = evrp_data['depot']
    all_customers = evrp_data['customers'][:]
    vehicles = evrp_data['vehicles']
    energy_capacity = evrp_data['energy_capacity']
    capacity = evrp_data['capacity']
    demands = evrp_data['demands']
    coords = evrp_data['coords']
    stations = evrp_data['stations']
    consumption_rate = 1.0  # Energy consumed per unit distance
    
    random.shuffle(all_customers)
    chromosome = []
    
    # Track unassigned customers
    unassigned_customers = all_customers[:]
    
    # Multi-depot setup
    depot_assignment = []
    for v in range(vehicles):
        depot_assignment.append(depot[v % len(depot)])
    
    vehicle_routes = []  # Store all routes
    
    # Build routes for each vehicle
    for v in range(vehicles):
        if not unassigned_customers:
            break
            
        depot_node = depot_assignment[v]
        route = [depot_node]
        
        # Build route with energy and capacity consideration
        current_energy = energy_capacity
        current_capacity = 0  # Track current load
        current_node = depot_node
        
        customers_to_remove = []  # Track customers added to this route
        
        for c in unassigned_customers[:]:
            customer_demand = demands.get(c, 0)
            
            # Check if adding this customer exceeds capacity
            if current_capacity + customer_demand > capacity:
                # Route is full, move to next vehicle
                continue
            # Calculate distances
            dist_to_customer = calculate_distance(coords, current_node, c)
            energy_to_customer = dist_to_customer * consumption_rate
            
            # Check energy needed to return to depot after visiting customer
            dist_customer_to_depot = calculate_distance(coords, c, depot_node)
            energy_to_depot_from_customer = dist_customer_to_depot * consumption_rate
            
            # Total energy needed: go to customer + return to depot
            total_energy_needed = energy_to_customer + energy_to_depot_from_customer
            
            # Check if we need charging station
            if current_energy < total_energy_needed and stations:
                # Find nearest station and add it
                nearest_station = find_nearest_station(coords, current_node, stations)
                if nearest_station:
                    dist_to_station = calculate_distance(coords, current_node, nearest_station)
                    energy_to_station = dist_to_station * consumption_rate
                    
                    # Make sure we can reach the station
                    if current_energy >= energy_to_station:
                        route.append(nearest_station)
                        current_energy = energy_capacity  # Fully recharge
                        current_node = nearest_station
                        
                        # Recalculate from station to customer
                        dist_to_customer = calculate_distance(coords, current_node, c)
                        energy_to_customer = dist_to_customer * consumption_rate
            
            # Add customer to route
            route.append(c)
            current_energy -= energy_to_customer
            current_capacity += customer_demand  # Update load
            current_node = c
            customers_to_remove.append(c)  # Mark for removal from unassigned
        
        # Remove assigned customers from unassigned list
        for c in customers_to_remove:
            unassigned_customers.remove(c)
        
        # Check if we can return to depot, if not add station
        dist_to_depot = calculate_distance(coords, current_node, depot_node)
        energy_to_depot = dist_to_depot * consumption_rate
        
        if current_energy < energy_to_depot and stations:
            nearest_station = find_nearest_station(coords, current_node, stations)
            if nearest_station:
                route.append(nearest_station)
                current_energy = energy_capacity
        
        # Return to depot
        route.append(depot_node)
        vehicle_routes.append(route)
    
    # If there are still unassigned customers, create additional routes
    while unassigned_customers:
        depot_node = depot[0]  # Use first depot for extra routes
        route = [depot_node]
        current_energy = energy_capacity
        current_capacity = 0
        current_node = depot_node
        
        customers_to_remove = []
        
        for c in unassigned_customers[:]:
            customer_demand = demands.get(c, 0)
            
            if current_capacity + customer_demand > capacity:
                continue
            
            dist_to_customer = calculate_distance(coords, current_node, c)
            energy_to_customer = dist_to_customer * consumption_rate
            
            # Simple energy check
            dist_to_depot_from_c = calculate_distance(coords, c, depot_node)
            if current_energy >= energy_to_customer + dist_to_depot_from_c * consumption_rate:
                route.append(c)
                current_energy -= energy_to_customer
                current_capacity += customer_demand
                current_node = c
                customers_to_remove.append(c)
        
        for c in customers_to_remove:
            unassigned_customers.remove(c)
        
        route.append(depot_node)
        vehicle_routes.append(route)
    
    # Convert routes to chromosome format
    for i, route in enumerate(vehicle_routes):
        for node in route:
            chromosome.append(node)
        # Add separator except for last route
        if i < len(vehicle_routes) - 1:
            chromosome.append('|')
    
    return chromosome


def generate_initial_population(evrp_data, population_size=10):
    """Bangkitkan populasi awal sejumlah population_size kromosom."""
    population = []
    for _ in range(population_size):
        chromosome = generate_initial_chromosome(evrp_data)
        population.append(chromosome)
    return population


def print_chromosome(chromosome):
    """Cetak kromosom dalam format yang mudah dibaca."""
    return ' '.join(str(gene) for gene in chromosome)


if __name__ == "__main__":
    # Parse file E-n32-k6-s7-edited.evrp
    filepath = "data/E-n32-k6-s7-edited.evrp"
    evrp_data = parse_evrp_file(filepath)
    
    print("=== Data EVRP ===")
    print(f"Depot: {evrp_data['depot']}")
    print(f"Customers: {evrp_data['customers']}")
    print(f"Stations: {evrp_data['stations']}")
    print(f"Total Vehicles: {evrp_data['vehicles']}")
    print(f"Capacity: {evrp_data['capacity']}")
    print(f"Energy Capacity: {evrp_data['energy_capacity']}")
    print()
    
    # Bangkitkan populasi awal
    print("=== Populasi Awal ===")
    population = generate_initial_population(evrp_data, population_size=5)
    for idx, chromosome in enumerate(population):
        print(f"Kromosom {idx + 1}: {print_chromosome(chromosome)}")
