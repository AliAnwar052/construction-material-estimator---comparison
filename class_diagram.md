# Class Diagram

```mermaid
classDiagram
    class AppError
    AppError <|-- ValidationError
    AppError <|-- AuthError
    AppError <|-- NotFoundError
    AppError <|-- DuplicateError
    AppError <|-- StockError
    AppError <|-- StorageError

    class SupplierOffer {
        +str supplier
        +str phone
        +float price
        +float stock
        +create()$
    }
    class Material {
        +str name
        +str category
        +str unit
        +float per_sqft
        +float low_stock_level
        +list offers
        +quantity_needed(area, wastage)
        +discount_percent(qty)
        +unit_price(offer, qty)
        +add_offer() remove_offer() find_offer()
        +cheapest_price() total_stock() low_offers()
        +create()$
    }
    class BulkDiscountMaterial {
        +list tiers
        +discount_percent(qty)
        +parse_tiers()$
    }
    Material <|-- BulkDiscountMaterial
    Material "1" o-- "many" SupplierOffer

    class Catalog {
        +add_material() delete_material()
        +add_offer() update_offer() delete_offer()
        +query(text, category, sort, descending)
        +low_stock_alerts()
        +supplier_directory()
        +merge_from(other, overwrite)
        +to_rows() from_rows()$
    }
    Catalog "1" o-- "many" Material

    class ClientInfo {
        +name phone address site
    }
    class ProjectLine {
        +material supplier phone
        +quantity unit_price discount_pct
        +total
    }
    class Project {
        +name owner budget
        +labour_pct tax_pct discount_pct
        +add_line() remove_line() undo_last() clear()
        +materials_total labour_cost subtotal
        +discount_amount tax_amount grand_total
        +budget_status()
        +category_summary() item_summary()
    }
    Project "1" o-- "many" ProjectLine
    Project "1" o-- "1" ClientInfo

    class User {
        +username full_name salt password_hash
    }
    class AccountManager {
        +signup() login() logout() change_password()
    }
    AccountManager --> UserRepository
    AccountManager --> ActivityLog

    class Planner {
        +estimate() add_cheapest() add_quote()
        +smart_buy() apply_smart_buy()
        +stock_conflicts()
    }
    class Estimate
    class Quote
    class SmartBuyPlan
    class Allocation
    Planner ..> Estimate
    Estimate "1" o-- "many" Quote
    Planner ..> SmartBuyPlan
    SmartBuyPlan "1" o-- "many" Allocation

    class ReportService {
        +bill_text() export_txt() export_csv() export_pdf()
        +print_bill()
        +dashboard_stats() category_summary_text()
    }
    class MiniPdf
    ReportService ..> MiniPdf

    class CsvFile
    class UserRepository
    class CatalogRepository
    class ProjectRepository
    class ActivityLog
    class DataPaths
    UserRepository --> CsvFile
    CatalogRepository --> CsvFile
    ActivityLog --> CsvFile
    UserRepository --> User
    CatalogRepository --> Catalog
    ProjectRepository --> Project

    class AppContext {
        +catalog +accounts +planner +reports +project
        +new_project() open_project() save_project() delete_project()
        +import_catalog() export_catalog()
    }
    AppContext --> Catalog
    AppContext --> AccountManager
    AppContext --> Planner
    AppContext --> ReportService
    AppContext --> ProjectRepository

    class CLI
    class App
    CLI --> AppContext
    App --> AppContext
    App --> ThemeManager
    App --> AssetLoader
    App ..> SplashScreen
    App ..> LoginFrame
    App ..> SignupFrame
    App ..> DashboardFrame
    DashboardFrame ..> HomePage
    DashboardFrame ..> MaterialsPage
    DashboardFrame ..> EstimatePage
    DashboardFrame ..> ProjectPage
    DashboardFrame ..> ChartPage
    DashboardFrame ..> ActivityPage
```
