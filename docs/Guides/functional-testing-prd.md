# Evizent Core System Overview & Functional Testing Requirements

## Executive Summary

The core idea of this project is to scrape seat inventory from various "primaries" i.e. venues (tickets.com sites), and to list them at a markup at the various "secondary" markets, ie Stubhub, Vivid, seatgeek, etc. Then when a seat sells on the secondary market, we purchase the seat (almost immediately) and fulfill the secondary market order. "Skybox" is the name of the point of sale system that connects all the secondary markets and manages the listings, in other words, if a ticket sells on one secondary market, then the skybox system pulls the listing and notifies us to fulfill the order.

The project will grow over time to collect more data etc, but at this point, it's simply a tool for "cross listing" seats so to speak. 

Evizent Core is a ticket inventory management system that integrates with multiple external APIs (TicketsCom, Skybox) to synchronize event data, manage seat inventory, and facilitate ticket sales. This document outlines the system architecture and provides requirements for building comprehensive functional tests.

**Note**: Evizent is the parent company and Tellitix is a subsidiary focused on the arbitrage/mirroring opportunity of crosslisting seats. As Evizent expands into data science/prediction etc the distinction between the two projects will grow, but today they are almost synonymous. 

## System Architecture Overview

![Evizent Core System Architecture](./images/evizent-architecture-diagram.jpg)

**Business Model Flow**:
```
Primary Markets (tickets.com) → Evizent Core → Skybox → Secondary Markets
                                    ↓              ↓         (Stubhub, Vivid, etc.)
                              Seat/Price Data   Inventory
                                    ↓              ↓
                              Human Operator ← Orders ← Customer Purchase
                                    ↓
                              Ticket Fulfillment
```


**Key Components**:
- **Primary Sources**: Venue ticketing systems (tickets.com sites) where we scrape inventory
- **Evizent Core**: Central system that processes seat data, manages inventory, and coordinates fulfillment
- **Skybox**: Point-of-sale system that manages listings across multiple secondary markets
- **Secondary Markets**: Stubhub, Vivid, SeatGeek, etc. where marked-up tickets are listed for sale
- **Human Operator**: Handles order fulfillment when tickets sell on secondary markets

**Core Business Process**:
1. **Inventory Scraping**: Collect available seats and pricing from primary venue systems
2. **Price Markup**: Apply markup strategies for secondary market listing
3. **Cross-Listing**: Distribute inventory to multiple secondary markets via Skybox
4. **Order Management**: When tickets sell, immediately purchase from primary source
5. **Fulfillment**: Deliver tickets to end customer

## Core Workflows

A more complete outline of the workflow scripts can be found in the [Evizent-Core Outline Google Doc](https://docs.google.com/document/d/1rO8soMNMvV0fXIRGCZjFiNK0mnO0zct8LrBKHU86_Ro/edit?usp=sharing)

A sketch of the workflow of the five scripts comprising the entire workflow can be found in the [script workflow diagram](docs/Architecture/script_workflow_diagram.pdf) an accompanying video explanation is here: [work flow video](https://photos.app.goo.gl/jKUeNevVMx2Az38bA)

Two important scripts of the 5 in the flow are detailed below:

### 1. Update Scheduled Events Workflow

**Purpose**: Processes scheduled events to populate detailed venue, section, pricing, and seating information.

**Script**: `evizent/scripts/update_scheduled_events.py`

**High-Level Flow**:
```
1. Query Database → Get events with status='scheduled'
2. Fetch Event Maps → Pull detailed event level XML from TicketsCom API
3. Parse & Store → Extract venue, section, pricing data  
4. Fetch Seat Maps → Pull detailed seat level XML from TicketsCom API
5. Process Seats → Create individual seat records

```

**Detailed Steps**:

#### Step 1: Get Scheduled Events
- Queries the database for events with `status='scheduled'`
- Filters for events in the next 24 hours (configurable)
- Returns list of events with agency, org_id, tickets_event_id

#### Step 2: Sync Event Maps
- **Input**: List of scheduled events
- **Process**: For each event, calls `TicketsComClient.get_event_maps_xml()`
- **Extracts & Creates**:
  - **Venues**: Name, address, capacity, layout information
  - **Sections**: Section codes, descriptions, capacity, availability
  - **Buyer Types**: Different ticket categories (full price, student, etc.)
  - **Price Scales**: Pricing tiers and costs for each buyer type
  - **Extended Definitions**: Special requirements, restrictions, features

#### Step 3: Sync Seat Maps  
- **Input**: Events with venue/section data populated
- **Process**: For each seatmap_id, calls `TicketsComClient.get_seat_maps_xml()`
- **Creates**:
  - **Individual Seats**: Row, seat number, section assignment, most importantly availability (is it still available to be purchased)
  - **Seatmaps**: Visual layout definitions
  - **Extended Definition Mappings**: Links special features to specific seats

**Key Database Tables Updated**:
- `events` (status changed to 'active')
- `venues` (venue information)
- `sections` (section details and inventory)
- `buyer_types` (ticket categories)
- `price_scales` (pricing information)
- `seats` (individual seat records)
- `extended_defs` (special features/restrictions)

### 2. Sync Skybox Inventory Workflow

**Purpose**: Synchronizes seat inventory between Skybox marketplace and internal database.

**Script**: `evizent/scripts/sync_skybox_inventory.py`

**High-Level Flow**:
```
1. Fetch Skybox Inventory → Get current inventory from Skybox API
2. Sync Seatpacks → Create/update seatpack records
3. Get Active Events → Query events with status='active'  
4. Sync Event Maps → Ensure venue/section data is current
5. Sync Seat Maps → Ensure seat data is current
6. Update Seatpacks → 
  a. as inventory sells, tickets become unavailable on tickets.com seatpacks are modified or removed accordingly.
  b. Regarding scheduled events (not yet posted to skybox) we Create new packs based on seat availability
```

**Key Concepts**:
- **Seatpack**: A group of contiguous seats being sold as a unit
- **Inventory Sync**: Ensures database matches Skybox's current inventory
- **Broadcast Status**: Controls whether seatpacks are visible on Skybox marketplace

## Data Model Overview

### Core Entities

```
Event
├── venue_id → Venue
├── schedule_id → Schedule  
├── tickets_event_id (external ID)
├── skybox_event_id (external ID)
├── status ('scheduled' | 'active')
└── event_date, onsale_date, offsale_date

Venue
├── tickets_venue_id (external ID)
├── skybox_venue_id (external ID)
├── code, name, address
└── capacity, orientation

Section  
├── event_id → Event
├── tickets_section_id (external ID)
├── code, description
└── capacity, available, max_contiguous

Seat
├── section_id → Section
├── row_label, seat_number
└── status, pricing_info

SeatPack
├── event_id → Event
├── section_id → Section
├── inventory_id (Skybox ID)
├── skybox_PO, skybox_line
├── list_price, broadcast
└── seats[] (many-to-many relationship)
```

## Integration Points

### External APIs

#### TicketsCom API
- **Event Maps**: Venue and event details in XML format
- **Seat Maps**: Seating chart and individual seat data in XML format
- **Authentication**: Agency/org_id based
- **Rate Limits**: Moderate usage limits

#### Skybox API  
- **Inventory Endpoint**: Current seatpack inventory in JSON
- **Bulk Operations**: Create, update, delete seatpacks
- **Authentication**: Token-based
- **Rate Limits**: Higher usage limits

### Data Synchronization Challenges

1. **ID Mapping**: Multiple external IDs for same entities
2. **Data Consistency**: Ensuring updates don't create duplicates  
3. **Error Handling**: API failures, malformed data, network issues
4. **Performance**: Large datasets, multiple API calls
5. **State Management**: Tracking which events need processing

## Functional Testing Requirements

### Testing Strategy: Golden Master Approach

**Concept**: Capture known-good behavior and detect regressions by comparing database states.

**Implementation**:
1. **Baseline Capture**: Run workflows with real data, save API responses and final database state
2. **Test Execution**: Mock API responses, run workflows, compare database state to baseline
3. **Regression Detection**: Any differences indicate potential regressions

### Test Categories

#### 1. Workflow Integration Tests

**Update Scheduled Events**:
- Test complete event processing pipeline
- Verify venue creation and updates
- Validate section and seat creation
- Check pricing and buyer type handling
- Confirm extended definition processing

**Sync Skybox Inventory**:
- Test seatpack synchronization
- Verify inventory updates and deletions
- Check broadcast status changes
- Validate seat assignment to packs

#### 2. Edge Case Tests

**Data Quality Issues**:
- Malformed XML responses
- Missing required fields
- Duplicate records
- Invalid date formats
- Encoding issues

**Business Logic Edge Cases**:
- Events with no sections
- Sections with no seats
- Zero-capacity venues
- Past event dates
- Conflicting external IDs

**API Failure Scenarios**:
- Network timeouts
- Authentication failures
- Rate limit exceeded
- Partial data responses
- Empty result sets

#### 3. Performance Tests

**Large Dataset Handling**:
- Events with 50,000+ seats
- Venues with 100+ sections
- Bulk seatpack operations
- High-frequency updates

**Concurrent Operations**:
- Multiple events processing simultaneously
- Skybox sync during event updates
- Database lock handling

#### 4. Data Integrity Tests

**Cross-System Consistency**:
- Verify TicketsCom data matches database
- Ensure Skybox inventory aligns with seatpacks
- Check referential integrity across tables

**State Transitions**:
- Event status changes (scheduled → active)
- Seatpack lifecycle (created → active → archived)
- Inventory availability updates

## Test Data Management

### Baseline Data Sources

**Production-Like Events**:
- Large venues (>10,000 seats)
- Complex seating (multiple levels, VIP sections)
- Various buyer types and pricing tiers
- Events with extended definitions

**Edge Case Events**:
- Small venues (<100 seats)
- Single-section venues
- Events with no pricing data
- Events with special restrictions

### Mock Data Strategy

**API Response Mocking**:
- Save real XML/JSON responses for reproducible tests
- Create synthetic responses for edge cases
- Version control test data alongside code

**Database Fixtures**:
- Minimal baseline database states
- Pre-populated reference data (schedules, venues)
- Isolated test environments

## Success Metrics

### Test Coverage Goals

- **Workflow Coverage**: 100% of critical paths tested
- **Edge Case Coverage**: 80% of identified edge cases covered
- **API Integration**: All external API endpoints mocked and tested
- **Database Operations**: All table CRUD operations validated

### Quality Gates

- **Zero Regressions**: No unintended changes to existing functionality
- **Fast Execution**: Full test suite runs in <10 minutes
- **Clear Failures**: Test failures provide actionable debugging information
- **Maintainable**: Tests remain stable as system evolves

### Operational Benefits

- **Confident Deployments**: High confidence in changes
- **Faster Development**: Quick feedback on regressions
- **Documentation**: Tests serve as executable system documentation
- **Debugging**: Baseline data aids in troubleshooting production issues

## Implementation Roadmap

### Phase 1: Core Workflow Tests (2-3 weeks)
- Implement update_scheduled_events regression test
- Implement sync_skybox_inventory regression test
- Set up baseline data capture process
- Create CI/CD integration

### Phase 2: Edge Case Coverage (2-3 weeks)  
- Add malformed data handling tests
- Implement API failure scenario tests
- Create performance benchmark tests
- Add data integrity validation tests

### Phase 3: Advanced Scenarios (2-3 weeks)
- Concurrent operation tests
- Large dataset performance tests
- Cross-workflow integration tests
- End-to-end business scenario tests

### Phase 4: Optimization & Maintenance (Ongoing)
- Test execution performance improvements
- Baseline data maintenance processes
- Test failure investigation workflows
- Documentation and training materials

## Getting Started

### Prerequisites
- Understanding of event ticketing domain
- Familiarity with XML/JSON data processing
- Experience with API integration testing
- Database query and analysis skills

### First Steps
1. **Review Existing Framework**: Study `tests/functional/` implementation
2. **Run Baseline Capture**: Generate test data for a simple event
3. **Execute Regression Test**: Verify the framework works end-to-end
4. **Analyze Test Data**: Understand database state differences
5. **Add New Test Cases**: Start with simple edge cases

### Resources
- **Code Repository**: `tests/functional/` directory
- **Documentation**: `tests/functional/README.md`
- **API Documentation**: TicketsCom and Skybox API docs
- **Database Schema**: Review `evizent/models.py`
- **Sample Data**: Use `make status` to see available test data 