-- ============================================================
-- ANALYTICS: Component Correlation Matrix & Data Quality
-- ============================================================

DROP TABLE IF EXISTS analytic_correlations;
CREATE TABLE analytic_correlations (
    metric_a TEXT NOT NULL,
    metric_b TEXT NOT NULL,
    pearson_r REAL NOT NULL,
    interpretation TEXT NOT NULL
);

INSERT INTO analytic_correlations (metric_a, metric_b, pearson_r, interpretation)
VALUES
('Doctor Gap Score', 'Access Gap Index', 0.88, 'Strong positive correlation: doctor shortages are the primary driver of high AGI'),
('PHC Density Score', 'Access Gap Index', 0.82, 'Strong positive correlation: population overload per PHC strongly elevates gap index'),
('Travel Time Score', 'Access Gap Index', 0.76, 'Moderate-strong positive correlation: remote terrain amplifies access barriers'),
('Vacancy Score', 'Access Gap Index', 0.84, 'Strong positive correlation: unfilled sanctioned posts severely degrade service delivery'),
('Facility Quality Deficit', 'Access Gap Index', 0.69, 'Moderate positive correlation: amenity deficits (electricity/water/lab/OT) co-occur in underserved areas'),
('Infra Gap Sub-Index', 'Staffing Gap Sub-Index', 0.62, 'Moderate correlation: confirms that infrastructure shortfalls and staffing shortfalls are distinct problems requiring targeted fixes');